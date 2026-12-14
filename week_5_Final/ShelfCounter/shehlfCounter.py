import base64
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import cv2 as cv
from ultralytics import YOLO


class ShelfCounter:
    def __init__(self, model_path="yolo11n.pt"):
        self.model_path = model_path
        self.model = None
        self.cap = cv.VideoCapture()
        self.is_playing = False
        self.after_id = None
        self.photo = None
        self.bottle_count = 0
        self.bottle_class_ids = set()
        self.minimum_bottle_count = 6
        self.low_count_alerted = False
        self.video_fps = 30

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
            self.video_path.set(video_path)
            self.status_text.set("Video is ready to play.")

    def play_video(self):
        if self.is_playing:
            return

        if not self.cap.isOpened():
            path = self.video_path.get().strip()
            if not path:
                messagebox.showwarning("No video selected", "Select a video file first.")
                return

            if not self.cap.open(path):
                self.cap.release()
                messagebox.showerror(
                    "Unable to open video",
                    "Could not open the selected file. Check the path and video format.",
                )
                self.status_text.set("Unable to open video.")
                return

            fps = self.cap.get(cv.CAP_PROP_FPS)
            self.video_fps = fps if fps > 0 else 30

        if self.model is None:
            try:
                self.model = YOLO(self.model_path)
                self.bottle_class_ids = {
                    class_id
                    for class_id, name in self.model.names.items()
                    if name.casefold() == "bottle"
                }
            except (FileNotFoundError, OSError, RuntimeError, ValueError) as error:
                self.cap.release()
                messagebox.showerror(
                    "Unable to load model",
                    f"An error occurred while loading the YOLO model:\n{error}",
                )
                self.status_text.set("Unable to load model.")
                return

        if not self.bottle_class_ids:
            self.cap.release()
            messagebox.showerror(
                "Bottle class unavailable",
                "The loaded YOLO model does not include a 'bottle' class.",
            )
            self.status_text.set("The model does not support bottle detection.")
            return

        self.is_playing = True
        self.status_text.set("Video is playing and being analyzed.")
        self.update_frame()

    def pause_video(self):
        if not self.is_playing:
            return

        self.is_playing = False
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
            self.after_id = None
        self.status_text.set("Video paused.")

    def stop_video(self):
        self.is_playing = False
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
            self.after_id = None
        self.cap.release()
        self.bottle_count = 0
        self.count_text.set("Bottles detected: 0")
        self.warning_text.set("")
        self.low_count_alerted = False
        self.video_label.configure(image="", text="Video preview will appear here")
        self.photo = None
        self.status_text.set("Video stopped.")

    def update_frame(self):
        if not self.is_playing:
            return

        success, frame = self.cap.read()
        if not success:
            self.is_playing = False
            self.after_id = None
            self.cap.set(cv.CAP_PROP_POS_FRAMES, 0)
            self.status_text.set("Video ended. Press Play to start again.")
            return

        try:
            result = self.model(frame, verbose=False)[0]
            self.bottle_count = sum(
                int(class_id) in self.bottle_class_ids
                for class_id in result.boxes.cls.tolist()
            )
            frame = result.plot()
            self.count_text.set(f"Bottles detected: {self.bottle_count}")
            if self.bottle_count < self.minimum_bottle_count:
                self.warning_text.set(
                    f"WARNING: Fewer than {self.minimum_bottle_count} bottles detected."
                )
                if not self.low_count_alerted:
                    self.low_count_alerted = True
                    messagebox.showwarning(
                        "Low bottle count",
                        f"Only {self.bottle_count} bottle(s) detected. "
                        f"The minimum is {self.minimum_bottle_count}.",
                    )
            else:
                self.warning_text.set("")

            encoded_success, encoded = cv.imencode(".png", frame)
            if not encoded_success:
                raise cv.error("Could not encode video frame as PNG.")
            self.photo = tk.PhotoImage(
                data=base64.b64encode(encoded).decode("ascii")
            )
            self.video_label.configure(image=self.photo, text="")
        except (cv.error, OSError, RuntimeError, ValueError, tk.TclError) as error:
            self.is_playing = False
            self.after_id = None
            messagebox.showerror(
                "Unable to process video", f"An error occurred while processing the video:\n{error}"
            )
            self.status_text.set("An error occurred while processing the video.")
            return

        delay = max(1, int(1000 / self.video_fps))
        self.after_id = self.root.after(delay, self.update_frame)

    def close(self):
        self.stop_video()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    ShelfCounter().run()
