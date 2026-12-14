import base64
import queue
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import cv2 as cv
from ultralytics import YOLO


class ShelfCounter:
    def __init__(self, model_path="yolo11n.pt"):
        self.model_path = model_path
        self.model = None
        self.bottle_class_ids = set()
        self.frame_queue = queue.Queue(maxsize=1)
        self.event_queue = queue.Queue()
        self.stop_event = threading.Event()
        self.pause_event = threading.Event()
        self.pause_event.set()
        self.worker_thread = None
        self.worker_run_id = 0
        self.queue_poll_id = None
        self.is_playing = False
        self.photo = None
        self.bottle_count = 0
        self.minimum_bottle_count = 6
        self.low_count_alerted = False

        self.root = tk.Tk()
        self.root.title("Shelf Counter")
        self.root.geometry("1000x700")
        self.root.minsize(720, 520)
        self.root.configure(bg="#f3f5f8")
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.video_path = tk.StringVar()
        self.status_text = tk.StringVar(value="Select a video to get started.")
        self.count_text = tk.StringVar(value="Bottles detected: 0")
        self.warning_text = tk.StringVar()
        self.create_widgets()
        self.queue_poll_id = self.root.after(30, self.poll_worker_queues)

    def create_widgets(self):
        main = ttk.Frame(self.root, padding=20)
        main.pack(fill="both", expand=True)

        ttk.Label(main, text="Shelf Counter", font=("Segoe UI", 22, "bold")).pack(
            anchor="w"
        )
        ttk.Label(
            main,
            text="Select a video file to start shelf counting.",
            font=("Segoe UI", 10),
        ).pack(anchor="w", pady=(2, 16))

        count_frame = ttk.Frame(main)
        count_frame.pack(fill="x", pady=(0, 12))
        ttk.Label(
            count_frame, textvariable=self.count_text, font=("Segoe UI", 13, "bold")
        ).pack(side="left")
        ttk.Label(
            count_frame,
            textvariable=self.warning_text,
            foreground="#b91c1c",
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left", padx=(18, 0))

        path_frame = ttk.Frame(main)
        path_frame.pack(fill="x", pady=(0, 14))
        ttk.Label(path_frame, text="Video path").pack(side="left", padx=(0, 10))
        self.path_entry = ttk.Entry(path_frame, textvariable=self.video_path)
        self.path_entry.pack(side="left", fill="x", expand=True)
        ttk.Button(path_frame, text="Browse...", command=self.browse_video).pack(
            side="left", padx=(10, 0)
        )

        self.video_label = tk.Label(
            main,
            text="Video preview will appear here",
            bg="#111827",
            fg="#e5e7eb",
            font=("Segoe UI", 14),
            anchor="center",
        )
        self.video_label.pack(fill="both", expand=True)

        info_frame = ttk.Frame(main)
        info_frame.pack(fill="x", pady=(12, 8))
        ttk.Label(info_frame, textvariable=self.status_text).pack(side="right")

        controls = ttk.Frame(main)
        controls.pack(pady=(4, 0))
        ttk.Button(controls, text="Play", command=self.play_video).pack(
            side="left", padx=5
        )
        ttk.Button(controls, text="Pause", command=self.pause_video).pack(
            side="left", padx=5
        )
        ttk.Button(controls, text="Stop", command=self.stop_video).pack(
            side="left", padx=5
        )

    def browse_video(self):
        video_path = filedialog.askopenfilename(
            title="Select a video file",
            filetypes=[
                ("Video files", "*.mp4 *.avi *.mov *.mkv"),
                ("All files", "*.*"),
            ],
        )
        if video_path:
            self.stop_video()
            self.worker_run_id += 1
            self.video_path.set(video_path)
            self.status_text.set("Video is ready to play.")

    def play_video(self):
        if self.worker_thread is not None and self.worker_thread.is_alive():
            if self.stop_event.is_set():
                self.status_text.set("Stopping the previous video. Please wait.")
            elif not self.is_playing:
                self.pause_event.set()
                self.is_playing = True
                self.status_text.set("Video is playing and being analyzed.")
            return

        path = self.video_path.get().strip()
        if not path:
            messagebox.showwarning("No video selected", "Select a video file first.")
            return

        self.clear_queue(self.frame_queue)
        self.clear_queue(self.event_queue)
        self.worker_run_id += 1
        run_id = self.worker_run_id
        self.stop_event.clear()
        self.pause_event.set()
        self.is_playing = True
        self.status_text.set("Video is playing and being analyzed.")
        self.worker_thread = threading.Thread(
            target=self.process_video,
            args=(path, run_id),
            name="ShelfCounterVideoWorker",
            daemon=True,
        )
        self.worker_thread.start()

    def pause_video(self):
        if not self.is_playing:
            return

        self.is_playing = False
        self.pause_event.clear()
        self.status_text.set("Video paused.")

    def stop_video(self):
        self.is_playing = False
        self.stop_event.set()
        self.pause_event.set()
        self.clear_queue(self.frame_queue)
        self.bottle_count = 0
        self.count_text.set("Bottles detected: 0")
        self.warning_text.set("")
        self.low_count_alerted = False
        self.video_label.configure(image="", text="Video preview will appear here")
        self.photo = None
        if self.worker_thread is not None and self.worker_thread.is_alive():
            self.status_text.set("Stopping video...")
        else:
            self.status_text.set("Video stopped.")

    @staticmethod
    def clear_queue(message_queue):
        while True:
            try:
                message_queue.get_nowait()
            except queue.Empty:
                return

    def enqueue_latest_frame(self, frame_data):
        try:
            self.frame_queue.put_nowait(frame_data)
        except queue.Full:
            try:
                self.frame_queue.get_nowait()
            except queue.Empty:
                pass
            self.frame_queue.put_nowait(frame_data)

    def process_video(self, video_path, run_id):
        capture = None
        outcome = "finished"
        error_message = None
        try:
            capture = cv.VideoCapture(video_path)
            if not capture.isOpened():
                raise OSError(
                    "Could not open the selected video. Check the path and file format."
                )

            if self.model is None:
                self.model = YOLO(self.model_path)
                self.bottle_class_ids = {
                    class_id
                    for class_id, name in self.model.names.items()
                    if name.casefold() == "bottle"
                }
            if not self.bottle_class_ids:
                raise ValueError("The loaded YOLO model does not include a 'bottle' class.")

            fps = capture.get(cv.CAP_PROP_FPS)
            frame_interval = 1.0 / (fps if fps > 0 else 30)

            while not self.stop_event.is_set():
                if not self.pause_event.wait(timeout=0.1):
                    continue
                if self.stop_event.is_set():
                    break

                frame_started = time.monotonic()
                success, frame = capture.read()
                if not success:
                    break

                result = self.model(frame, verbose=False)[0]
                bottle_count = sum(
                    int(class_id) in self.bottle_class_ids
                    for class_id in result.boxes.cls.tolist()
                )
                encoded_success, encoded = cv.imencode(".png", result.plot())
                if not encoded_success:
                    raise cv.error("Could not encode video frame as PNG.")
                if self.stop_event.is_set():
                    break

                encoded_frame = base64.b64encode(encoded).decode("ascii")
                self.enqueue_latest_frame((run_id, encoded_frame, bottle_count))

                remaining = frame_interval - (time.monotonic() - frame_started)
                if remaining > 0 and self.stop_event.wait(remaining):
                    break
        except (cv.error, FileNotFoundError, OSError, RuntimeError, ValueError) as error:
            outcome = "error"
            error_message = str(error)
        finally:
            if capture is not None:
                capture.release()
            self.event_queue.put((run_id, outcome, error_message))

    def poll_worker_queues(self):
        latest_frame = None
        while True:
            try:
                frame_data = self.frame_queue.get_nowait()
            except queue.Empty:
                break
            if frame_data[0] == self.worker_run_id:
                latest_frame = frame_data

        if latest_frame is not None and not self.stop_event.is_set():
            self.display_frame(latest_frame[1], latest_frame[2])

        while True:
            try:
                run_id, outcome, error_message = self.event_queue.get_nowait()
            except queue.Empty:
                break
            if run_id != self.worker_run_id:
                continue

            self.is_playing = False
            self.worker_thread = None
            if self.stop_event.is_set():
                self.status_text.set("Video stopped.")
            elif outcome == "error":
                self.status_text.set("An error occurred while processing the video.")
                messagebox.showerror("Unable to process video", error_message)
            elif outcome == "finished":
                self.status_text.set("Video ended. Press Play to start again.")
            else:
                self.status_text.set("Video stopped.")

        self.queue_poll_id = self.root.after(30, self.poll_worker_queues)

    def display_frame(self, encoded_frame, bottle_count):
        self.photo = tk.PhotoImage(data=encoded_frame)
        self.video_label.configure(image=self.photo, text="")
        self.bottle_count = bottle_count
        self.count_text.set(f"Bottles detected: {bottle_count}")

        if bottle_count < self.minimum_bottle_count:
            self.warning_text.set(
                f"WARNING: Fewer than {self.minimum_bottle_count} bottles detected."
            )
            if not self.low_count_alerted:
                self.low_count_alerted = True
                messagebox.showwarning(
                    "Low bottle count",
                    f"Only {bottle_count} bottle(s) detected. "
                    f"The minimum is {self.minimum_bottle_count}.",
                )
        else:
            self.warning_text.set("")

    def close(self):
        self.stop_video()
        if self.queue_poll_id is not None:
            self.root.after_cancel(self.queue_poll_id)
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    ShelfCounter().run()
