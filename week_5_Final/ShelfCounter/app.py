import os
import queue
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from config import DEFAULT_CLASSES, SETTINGS_FILE, find_model_path, load_json, save_json
from event_log import EventLogPanel
from pipeline import VideoPipeline
from stats_panel import StatsPanel
from video_view import VideoView


class ShelfCounterApp:
    def __init__(self, model_path=None):
        self.pipeline = VideoPipeline(model_path or find_model_path("yolo11n.pt"))
        self.poll_after_id = None
        self.is_running = False
        self.is_paused = False
        self.low_stock_active = False
        self.low_streak = 0
        self.ok_streak = 0
        self.debounce_frames = 3

        self.root = tk.Tk()
        self.root.title("Smart Vision Monitor - Shelf Counter")
        self.root.geometry("1280x780")
        self.root.minsize(1020, 660)
        self.root.configure(bg="#f3f5f8")
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.source_mode_var = tk.StringVar(value="video")
        self.video_path_var = tk.StringVar()
        self.camera_index_var = tk.IntVar(value=0)
        self.confidence_var = tk.DoubleVar(value=0.35)
        self.confidence_label_var = tk.StringVar(value="0.35")
        self.min_threshold_var = tk.IntVar(value=6)
        self.frame_skip_var = tk.IntVar(value=1)
        self.class_vars = {c: tk.BooleanVar(value=(c in ("bottle", "cup"))) for c in DEFAULT_CLASSES}
        self.roi_vars = [tk.StringVar() for _ in range(4)]

        self.fps_var = tk.StringVar(value="FPS: 0.0")
        self.shelf_count_var = tk.StringVar(value="Shelf Items: 0")
        self.total_count_var = tk.StringVar(value="Frame Detections: 0")
        self.alert_var = tk.StringVar(value="Status: Ready")
        self.status_var = tk.StringVar(value="Select a video file or webcam, then click Start.")

        self._build_ui()
        self.load_settings(SETTINGS_FILE, silent=True)
        self.sync_config()
        self.poll_after_id = self.root.after(30, self.poll_worker_queues)

    def _build_ui(self):
        try:
            ttk.Style().theme_use("clam")
        except tk.TclError:
            pass

        outer = ttk.Frame(self.root, padding=12)
        outer.pack(fill="both", expand=True)

        # Source & playback bar
        top = ttk.LabelFrame(outer, text="Video Source & Controls", padding=8)
        top.pack(fill="x", pady=(0, 8))
        for text, val in (("Video File", "video"), ("Webcam", "webcam")):
            ttk.Radiobutton(
                top, text=text, variable=self.source_mode_var, value=val, command=self._on_source_mode
            ).pack(side="left", padx=(0, 8))

        self.path_entry = ttk.Entry(top, textvariable=self.video_path_var)
        self.path_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.browse_btn = ttk.Button(top, text="Browse...", command=self.browse_video)
        self.browse_btn.pack(side="left", padx=(0, 10))

        ttk.Label(top, text="Cam ID:").pack(side="left", padx=(0, 4))
        self.cam_spin = ttk.Spinbox(top, from_=0, to=5, width=4, textvariable=self.camera_index_var)
        self.cam_spin.pack(side="left", padx=(0, 12))

        ttk.Button(top, text="Start", command=self.start_pipeline).pack(side="left", padx=3)
        self.pause_btn = ttk.Button(top, text="Pause", command=self.toggle_pause)
        self.pause_btn.pack(side="left", padx=3)
        ttk.Button(top, text="Stop", command=self.stop_pipeline).pack(side="left", padx=3)

        body = ttk.Frame(outer)
        body.pack(fill="both", expand=True)
        left = ttk.Frame(body)
        left.pack(side="left", fill="both", expand=True, padx=(0, 10))
        right = ttk.Frame(body, width=400)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)

        metrics = ttk.Frame(left)
        metrics.pack(fill="x", pady=(0, 6))
        ttk.Label(metrics, textvariable=self.shelf_count_var, font=("Segoe UI", 12, "bold")).pack(side="left", padx=(0, 14))
        ttk.Label(metrics, textvariable=self.total_count_var, font=("Segoe UI", 10)).pack(side="left", padx=(0, 14))
        ttk.Label(metrics, textvariable=self.fps_var, font=("Segoe UI", 10, "bold")).pack(side="left")

        self.alert_label = tk.Label(
            metrics, textvariable=self.alert_var, bg="#e5e7eb", fg="#111827",
            font=("Segoe UI", 10, "bold"), padx=10, pady=3,
        )
        self.alert_label.pack(side="right")

        self.video_view = VideoView(left, on_roi_selected=self._on_roi_dragged)
        self.video_view.pack(fill="both", expand=True)

        roi_bar = ttk.LabelFrame(left, text="Shelf Region (ROI) & Threshold", padding=8)
        roi_bar.pack(fill="x", pady=(8, 0))
        for label, var in zip(("X1:", "Y1:", "X2:", "Y2:"), self.roi_vars):
            ttk.Label(roi_bar, text=label).pack(side="left", padx=(0, 2))
            ttk.Entry(roi_bar, textvariable=var, width=6).pack(side="left", padx=(0, 8))
        ttk.Button(roi_bar, text="Apply ROI", command=self.apply_roi_entries).pack(side="left", padx=3)
        ttk.Button(roi_bar, text="Clear ROI", command=self.clear_roi).pack(side="left", padx=3)
        ttk.Separator(roi_bar, orient="vertical").pack(side="left", fill="y", padx=10)
        ttk.Label(roi_bar, text="Min Items:").pack(side="left", padx=(0, 4))
        min_spin = ttk.Spinbox(roi_bar, from_=1, to=100, width=5, textvariable=self.min_threshold_var, command=self.sync_config)
        min_spin.pack(side="left")
        min_spin.bind("<FocusOut>", lambda _e: self.sync_config())
        min_spin.bind("<Return>", lambda _e: self.sync_config())

        # Live settings (F1 & F2)
        filt = ttk.LabelFrame(right, text="Live Detection Settings (No Restart)", padding=8)
        filt.pack(fill="x", pady=(0, 8))
        conf_row = ttk.Frame(filt)
        conf_row.pack(fill="x", pady=(0, 6))
        ttk.Label(conf_row, text="Confidence:").pack(side="left")
        ttk.Scale(conf_row, from_=0.10, to=0.95, variable=self.confidence_var, command=self._on_conf_change).pack(
            side="left", fill="x", expand=True, padx=8
        )
        ttk.Label(conf_row, textvariable=self.confidence_label_var, width=5).pack(side="right")

        cls_row = ttk.Frame(filt)
        cls_row.pack(fill="x", pady=(0, 6))
        ttk.Label(cls_row, text="Classes:").pack(side="left", padx=(0, 6))
        for name in DEFAULT_CLASSES:
            ttk.Checkbutton(cls_row, text=name, variable=self.class_vars[name], command=self.sync_config).pack(side="left", padx=2)

        perf_row = ttk.Frame(filt)
        perf_row.pack(fill="x")
        ttk.Label(perf_row, text="Frame Skip:").pack(side="left", padx=(0, 6))
        skip_spin = ttk.Spinbox(perf_row, from_=1, to=5, width=4, textvariable=self.frame_skip_var, command=self.sync_config)
        skip_spin.pack(side="left")
        skip_spin.bind("<FocusOut>", lambda _e: self.sync_config())
        skip_spin.bind("<Return>", lambda _e: self.sync_config())
        ttk.Button(perf_row, text="Load JSON", command=self.load_settings_dialog).pack(side="right", padx=(4, 0))
        ttk.Button(perf_row, text="Save JSON", command=self.save_settings_dialog).pack(side="right")

        self.stats_panel = StatsPanel(right)
        self.stats_panel.pack(fill="x", pady=(0, 8))

        self.event_log = EventLogPanel(right, on_status=self.status_var.set)
        self.event_log.pack(fill="both", expand=True)

        ttk.Label(outer, textvariable=self.status_var).pack(anchor="w", pady=(6, 0))
        self._on_source_mode()

    def _on_source_mode(self):
        is_vid = self.source_mode_var.get() == "video"
        self.path_entry.configure(state="normal" if is_vid else "disabled")
        self.browse_btn.configure(state="normal" if is_vid else "disabled")
        self.cam_spin.configure(state="disabled" if is_vid else "normal")

    def _on_conf_change(self, _val=None):
        self.confidence_label_var.set(f"{float(self.confidence_var.get()):.2f}")
        self.sync_config()

    def _on_roi_dragged(self, box):
        self.set_roi_box(box)
        self.status_var.set(f"Shelf ROI drawn: {box}")

    def sync_config(self):
        try:
            min_th = max(1, int(self.min_threshold_var.get()))
        except (tk.TclError, ValueError):
            min_th = 6
        try:
            skip = max(1, min(10, int(self.frame_skip_var.get())))
        except (tk.TclError, ValueError):
            skip = 1

        self.pipeline.update_config(
            confidence=round(float(self.confidence_var.get()), 2),
            selected_classes={k for k, v in self.class_vars.items() if v.get()},
            min_threshold=min_th,
            frame_skip=skip,
        )
        self.stats_panel.set_threshold(min_th)

    def record_event(self, event_type, count, details):
        self.event_log.add(event_type, count, self.pipeline.get_config()["min_threshold"], details)

    def set_roi_box(self, roi_box, log_event=True):
        self.pipeline.update_config(roi_box=roi_box)
        vals = ("", "", "", "") if roi_box is None else tuple(str(v) for v in roi_box)
        for var, val in zip(self.roi_vars, vals):
            var.set(val)
        if log_event:
            self.record_event("ROI_CLEARED" if roi_box is None else "ROI_UPDATED", "", "Full frame active" if roi_box is None else f"ROI {roi_box}")

    def apply_roi_entries(self):
        try:
            x1, y1, x2, y2 = (int(v.get().strip()) for v in self.roi_vars)
        except ValueError:
            messagebox.showwarning("Invalid ROI", "Enter integers for X1, Y1, X2, Y2.")
            return
        left, right = sorted((max(0, x1), max(0, x2)))
        top, bottom = sorted((max(0, y1), max(0, y2)))
        if right - left < 10 or bottom - top < 10:
            messagebox.showwarning("ROI too small", "Shelf ROI must be at least 10x10 px.")
            return
        self.set_roi_box((left, top, right, bottom))
        self.status_var.set(f"Shelf ROI applied: ({left}, {top}) - ({right}, {bottom})")

    def clear_roi(self):
        self.set_roi_box(None)
        self.status_var.set("Shelf ROI cleared.")

    def browse_video(self):
        path = filedialog.askopenfilename(
            title="Select a video file",
            filetypes=[("Video files", "*.mp4 *.avi *.mov *.mkv"), ("All files", "*.*")],
        )
        if path:
            self.stop_pipeline()
            self.source_mode_var.set("video")
            self._on_source_mode()
            self.video_path_var.set(path)
            self.status_var.set("Video selected. Click Start.")

    def save_settings(self, filepath):
        cfg = self.pipeline.get_config()
        try:
            cam_id = int(self.camera_index_var.get())
        except (tk.TclError, ValueError):
            cam_id = 0
        save_json(filepath, {
            "source_mode": self.source_mode_var.get(),
            "video_path": self.video_path_var.get().strip(),
            "camera_index": cam_id,
            "confidence": cfg["confidence"],
            "selected_classes": sorted(cfg["selected_classes"]),
            "min_threshold": cfg["min_threshold"],
            "frame_skip": cfg["frame_skip"],
            "roi_box": list(cfg["roi_box"]) if cfg["roi_box"] else None,
        })

    def load_settings(self, filepath, silent=False):
        path = Path(filepath)
        if not path.is_file():
            if not silent:
                messagebox.showwarning("Not found", f"Settings file not found:\n{path}")
            return False
        try:
            data = load_json(path)
        except Exception as exc:
            if not silent:
                messagebox.showerror("Load failed", str(exc))
            return False

        if data.get("source_mode") in ("video", "webcam"):
            self.source_mode_var.set(data["source_mode"])
        self.video_path_var.set(str(data.get("video_path", "")))
        self.camera_index_var.set(int(data.get("camera_index", 0)))
        conf = max(0.10, min(0.95, float(data.get("confidence", 0.35))))
        self.confidence_var.set(conf)
        self.confidence_label_var.set(f"{conf:.2f}")
        saved_cls = set(data.get("selected_classes", ["bottle", "cup"]))
        for name, var in self.class_vars.items():
            var.set(name in saved_cls)
        self.min_threshold_var.set(max(1, int(data.get("min_threshold", 6))))
        self.frame_skip_var.set(max(1, min(5, int(data.get("frame_skip", 1)))))
        roi = data.get("roi_box")
        self.set_roi_box(tuple(int(v) for v in roi) if isinstance(roi, list) and len(roi) == 4 else None, log_event=False)
        self._on_source_mode()
        self.sync_config()
        if not silent:
            self.status_var.set(f"Loaded settings from {path.name}.")
        return True

    def save_settings_dialog(self):
        path = filedialog.asksaveasfilename(
            title="Save settings", initialdir=str(SETTINGS_FILE.parent),
            initialfile="settings.json", defaultextension=".json",
            filetypes=[("JSON files", "*.json")],
        )
        if path:
            try:
                self.save_settings(path)
                self.status_var.set(f"Saved settings to {Path(path).name}.")
            except OSError as exc:
                messagebox.showerror("Save failed", str(exc))

    def load_settings_dialog(self):
        path = filedialog.askopenfilename(
            title="Load settings", initialdir=str(SETTINGS_FILE.parent),
            filetypes=[("JSON files", "*.json")],
        )
        if path:
            self.load_settings(path, silent=False)

    def start_pipeline(self):
        if self.is_running and self.is_paused:
            self.pipeline.set_paused(False)
            self.is_paused = False
            self.pause_btn.configure(text="Pause")
            self.status_var.set("Resumed.")
            return
        if self.is_running:
            return

        self.sync_config()
        is_webcam = self.source_mode_var.get() == "webcam"
        if is_webcam:
            try:
                source = int(self.camera_index_var.get())
            except (tk.TclError, ValueError):
                messagebox.showwarning("Invalid camera", "Camera ID must be an integer.")
                return
            desc = f"Webcam #{source}"
        else:
            source = self.video_path_var.get().strip()
            if not source or not os.path.isfile(source):
                messagebox.showerror("Invalid video", "Select an existing video file first.")
                return
            desc = Path(source).name

        self.is_running = True
        self.is_paused = False
        self.low_stock_active = False
        self.low_streak = self.ok_streak = 0
        self.stats_panel.reset()
        self.pause_btn.configure(text="Pause")
        self.alert_var.set("Status: Running")
        self.alert_label.configure(bg="#dbeafe", fg="#1e3a8a")
        self.status_var.set(f"Starting {desc}...")
        self.record_event("SESSION_STARTED", "", f"Source: {desc}")
        self.pipeline.start(source, is_webcam)

    def toggle_pause(self):
        if not self.is_running:
            return
        self.is_paused = not self.is_paused
        self.pipeline.set_paused(self.is_paused)
        self.pause_btn.configure(text="Resume" if self.is_paused else "Pause")
        self.status_var.set("Paused." if self.is_paused else "Running.")

    def stop_pipeline(self, log_stop=True):
        was_running = self.is_running
        self.is_running = self.is_paused = False
        self.pipeline.stop()
        self.pause_btn.configure(text="Pause")
        self.fps_var.set("FPS: 0.0")
        self.shelf_count_var.set("Shelf Items: 0")
        self.total_count_var.set("Frame Detections: 0")
        self.alert_var.set("Status: Stopped")
        self.alert_label.configure(bg="#e5e7eb", fg="#111827")
        self.video_view.show_placeholder()
        if was_running and log_stop:
            self.record_event("SESSION_STOPPED", "", "Stopped by user")
        self.status_var.set("Stopped.")

    def poll_worker_queues(self):
        latest = None
        while True:
            try:
                item = self.pipeline.display_queue.get_nowait()
            except queue.Empty:
                break
            if item[0] == self.pipeline.run_id:
                latest = item

        if latest and self.is_running and not self.pipeline.stop_event.is_set():
            self._handle_frame(latest)

        while True:
            try:
                rid, kind, text = self.pipeline.status_queue.get_nowait()
            except queue.Empty:
                break
            if rid != self.pipeline.run_id:
                continue
            if kind == "info":
                self.status_var.set(text)
            elif kind == "finished":
                self.is_running = self.is_paused = False
                self.pause_btn.configure(text="Pause")
                self.status_var.set("Video ended. Click Start to replay.")
                self.alert_var.set("Status: Finished")
                self.alert_label.configure(bg="#e5e7eb", fg="#111827")
                self.record_event("SOURCE_ENDED", "", text or "Video finished")
            elif kind == "error":
                self.is_running = self.is_paused = False
                self.pause_btn.configure(text="Pause")
                self.status_var.set(f"Error: {text}")
                self.alert_var.set("Status: Error")
                self.alert_label.configure(bg="#fee2e2", fg="#991b1b")
                self.record_event("ERROR", "", text or "Unknown error")
                messagebox.showerror("Playback Error", text)

        self.poll_after_id = self.root.after(30, self.poll_worker_queues)

    def _handle_frame(self, payload):
        _, rgb, fw, fh, shelf_cnt, total_cnt, fps, low_stock, min_th = payload
        self.video_view.render_rgb(rgb, fw, fh)
        self.fps_var.set(f"FPS: {fps:.1f}")
        self.shelf_count_var.set(f"Shelf Items: {shelf_cnt}")
        self.total_count_var.set(f"Frame Detections: {total_cnt}")

        if low_stock:
            self.alert_var.set(f"LOW STOCK: {shelf_cnt} < {min_th}")
            self.alert_label.configure(bg="#fee2e2", fg="#b91c1c")
            self.low_streak += 1
            self.ok_streak = 0
            if not self.low_stock_active and self.low_streak >= self.debounce_frames:
                self.low_stock_active = True
                self.record_event("LOW_STOCK", shelf_cnt, f"Count {shelf_cnt} below min {min_th}")
        else:
            self.alert_var.set(f"STOCK OK: {shelf_cnt} / {min_th}")
            self.alert_label.configure(bg="#dcfce7", fg="#166534")
            self.ok_streak += 1
            self.low_streak = 0
            if self.low_stock_active and self.ok_streak >= self.debounce_frames:
                self.low_stock_active = False
                self.record_event("STOCK_RESTORED", shelf_cnt, f"Count recovered to {shelf_cnt}")

        self.stats_panel.push(shelf_cnt, min_th)

    def close(self):
        self.stop_pipeline(log_stop=False)
        try:
            self.save_settings(SETTINGS_FILE)
        except OSError:
            pass
        if self.poll_after_id is not None:
            try:
                self.root.after_cancel(self.poll_after_id)
            except tk.TclError:
                pass
        self.root.destroy()

    def run(self):
        self.root.mainloop()
