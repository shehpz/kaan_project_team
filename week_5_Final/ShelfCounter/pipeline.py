import os
import queue
import threading
import time
from collections import deque
from pathlib import Path

import cv2 as cv
import numpy as np
from ultralytics import YOLO


def clear_queue(q):
    while True:
        try:
            q.get_nowait()
        except queue.Empty:
            return


def put_drop_oldest(q, item):
    # Drop oldest item so live view stays real-time
    try:
        q.put_nowait(item)
    except queue.Full:
        try:
            q.get_nowait()
        except queue.Empty:
            pass
        try:
            q.put_nowait(item)
        except queue.Full:
            pass


def build_roi_contour(roi_box, width, height):
    if not roi_box:
        return None
    x1, y1, x2, y2 = (int(v) for v in roi_box)
    left, right = sorted((max(0, min(width - 1, x1)), max(0, min(width - 1, x2))))
    top, bottom = sorted((max(0, min(height - 1, y1)), max(0, min(height - 1, y2))))
    if right - left < 5 or bottom - top < 5:
        return None
    return np.array([[left, top], [right, top], [right, bottom], [left, bottom]], dtype=np.int32)


class VideoPipeline:
    def __init__(self, model_path):
        self.model_path = model_path
        self.model = None
        self.model_lock = threading.Lock()

        self.capture_queue = queue.Queue(maxsize=2)
        self.display_queue = queue.Queue(maxsize=2)
        self.status_queue = queue.Queue(maxsize=32)

        self.config_lock = threading.Lock()
        self.stop_event = threading.Event()
        self.pause_event = threading.Event()
        self.pause_event.set()
        self.capture_done = threading.Event()
        self.model_ready = threading.Event()

        self.capture_thread = None
        self.inference_thread = None
        self.capture_end_reason = None
        self.run_id = 0

        self.config = {
            "confidence": 0.35,
            "selected_classes": {"bottle", "cup"},
            "min_threshold": 6,
            "frame_skip": 1,
            "roi_box": None,
        }

    def update_config(self, **kwargs):
        with self.config_lock:
            self.config.update(kwargs)

    def get_config(self):
        with self.config_lock:
            cfg = dict(self.config)
            cfg["selected_classes"] = set(self.config["selected_classes"])
            return cfg

    def start(self, source, is_webcam):
        self.join_workers()
        clear_queue(self.capture_queue)
        clear_queue(self.display_queue)
        clear_queue(self.status_queue)

        self.run_id += 1
        rid = self.run_id
        self.stop_event.clear()
        self.pause_event.set()
        self.capture_done.clear()
        self.model_ready.clear()
        self.capture_end_reason = None

        self.capture_thread = threading.Thread(
            target=self._capture_loop, args=(source, is_webcam, rid), daemon=True
        )
        self.inference_thread = threading.Thread(
            target=self._inference_loop, args=(rid,), daemon=True
        )
        self.capture_thread.start()
        self.inference_thread.start()
        return rid

    def set_paused(self, paused):
        if paused:
            self.pause_event.clear()
        else:
            self.pause_event.set()

    def join_workers(self, timeout=2.0):
        for attr in ("capture_thread", "inference_thread"):
            worker = getattr(self, attr)
            if worker is not None and worker.is_alive():
                worker.join(timeout=timeout)
            setattr(self, attr, None)

    def stop(self):
        self.stop_event.set()
        self.pause_event.set()
        self.capture_done.set()
        self.model_ready.set()
        clear_queue(self.capture_queue)
        clear_queue(self.display_queue)
        self.join_workers()
        clear_queue(self.capture_queue)
        clear_queue(self.display_queue)
        clear_queue(self.status_queue)

    def _open_capture(self, source, is_webcam):
        if is_webcam and os.name == "nt":
            cap = cv.VideoCapture(source, cv.CAP_DSHOW)
            if cap.isOpened():
                return cap
            cap.release()
        return cv.VideoCapture(source)

    def _capture_loop(self, source, is_webcam, rid):
        cap = None
        try:
            cap = self._open_capture(source, is_webcam)
            if not cap or not cap.isOpened():
                msg = (
                    f"Could not open webcam #{source}."
                    if is_webcam
                    else f"Could not open video file: {source}"
                )
                put_drop_oldest(self.status_queue, (rid, "error", msg))
                self.stop_event.set()
                return

            fps = cap.get(cv.CAP_PROP_FPS)
            interval = 1.0 / (fps if fps and 1.0 <= fps <= 120.0 else 30.0)
            frame_idx = 0

            while not self.stop_event.is_set() and not self.model_ready.wait(0.1):
                pass
            if self.stop_event.is_set():
                return

            put_drop_oldest(self.status_queue, (rid, "info", "Running YOLO detection..."))

            while not self.stop_event.is_set():
                if not self.pause_event.wait(0.1) or self.stop_event.is_set():
                    continue

                t0 = time.monotonic()
                ok, frame = cap.read()
                if not ok or frame is None:
                    self.capture_end_reason = (
                        ("error", "Webcam stream ended unexpectedly.")
                        if is_webcam
                        else ("finished", "Reached end of video.")
                    )
                    break

                frame_idx += 1
                if frame_idx % self.get_config()["frame_skip"] == 0:
                    put_drop_oldest(self.capture_queue, (rid, frame))

                if not is_webcam:
                    wait_s = interval - (time.monotonic() - t0)
                    if wait_s > 0 and self.stop_event.wait(wait_s):
                        break
        except Exception as exc:
            self.model_ready.set()
            put_drop_oldest(self.status_queue, (rid, "error", str(exc)))
            self.stop_event.set()
        finally:
            if cap is not None:
                cap.release()
            self.capture_done.set()

    def _load_model(self, rid):
        with self.model_lock:
            if self.model is None:
                put_drop_oldest(
                    self.status_queue,
                    (rid, "info", f"Loading {Path(self.model_path).name}..."),
                )
                self.model = YOLO(self.model_path)
            return self.model

    def _inference_loop(self, rid):
        try:
            model = self._load_model(rid)
            self.model_ready.set()
            name_to_id = {n.casefold(): int(i) for i, n in model.names.items()}
            times = deque(maxlen=20)

            while not self.stop_event.is_set():
                if not self.pause_event.wait(0.1) or self.stop_event.is_set():
                    continue

                try:
                    item_rid, frame = self.capture_queue.get(timeout=0.1)
                except queue.Empty:
                    if self.capture_done.is_set():
                        if not self.stop_event.is_set() and self.capture_end_reason:
                            kind, detail = self.capture_end_reason
                            put_drop_oldest(self.status_queue, (rid, kind, detail))
                        break
                    continue

                if item_rid != rid:
                    continue

                cfg = self.get_config()
                class_ids = sorted(
                    name_to_id[c.casefold()]
                    for c in cfg["selected_classes"]
                    if c.casefold() in name_to_id
                )

                annotated = frame.copy()
                h, w = annotated.shape[:2]
                roi = build_roi_contour(cfg["roi_box"], w, h)
                shelf_count, total_count = 0, 0

                if class_ids:
                    res = model(frame, conf=cfg["confidence"], classes=class_ids, verbose=False)[0]
                    if res.boxes is not None and len(res.boxes):
                        boxes = res.boxes.xyxy.cpu().numpy()
                        clss = res.boxes.cls.cpu().numpy().astype(int)
                        confs = res.boxes.conf.cpu().numpy()
                        for box, cid, score in zip(boxes, clss, confs):
                            total_count += 1
                            x1, y1, x2, y2 = (int(v) for v in box)
                            cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
                            inside = True if roi is None else cv.pointPolygonTest(roi, (cx, cy), False) >= 0
                            if inside:
                                shelf_count += 1
                                color = (34, 197, 94)
                            else:
                                color = (156, 163, 175)
                            cv.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
                            cv.circle(annotated, (int(cx), int(cy)), 4, color, -1)
                            cv.putText(
                                annotated,
                                f"{model.names[cid]} {score:.2f}",
                                (x1, max(18, y1 - 6)),
                                cv.FONT_HERSHEY_SIMPLEX,
                                0.55,
                                color,
                                2,
                                cv.LINE_AA,
                            )

                min_th = cfg["min_threshold"]
                low_stock = shelf_count < min_th

                if roi is not None:
                    roi_color = (59, 59, 239) if low_stock else (60, 195, 75)
                    overlay = annotated.copy()
                    cv.fillPoly(overlay, [roi], roi_color)
                    cv.addWeighted(overlay, 0.16, annotated, 0.84, 0, annotated)
                    cv.polylines(annotated, [roi], True, roi_color, 2)
                    tag = f"SHELF: {shelf_count}/{min_th} ({'LOW' if low_stock else 'OK'})"
                    cv.putText(
                        annotated,
                        tag,
                        (int(roi[0][0]) + 6, max(22, int(roi[0][1]) + 22)),
                        cv.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        roi_color,
                        2,
                        cv.LINE_AA,
                    )

                now = time.monotonic()
                times.append(now)
                fps = (len(times) - 1) / (times[-1] - times[0]) if len(times) >= 2 and times[-1] > times[0] else 0.0

                hud = f"FPS: {fps:.1f} | Shelf: {shelf_count} (Min {min_th}) | Total: {total_count}"
                cv.rectangle(annotated, (8, 8), (470, 38), (17, 24, 39), -1)
                cv.putText(annotated, hud, (16, 29), cv.FONT_HERSHEY_SIMPLEX, 0.58, (255, 255, 255), 1, cv.LINE_AA)

                rgb = cv.cvtColor(annotated, cv.COLOR_BGR2RGB)
                put_drop_oldest(
                    self.display_queue,
                    (rid, rgb, w, h, shelf_count, total_count, fps, low_stock, min_th),
                )
        except Exception as exc:
            self.model_ready.set()
            put_drop_oldest(self.status_queue, (rid, "error", str(exc)))
            self.stop_event.set()
