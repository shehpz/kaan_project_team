import tkinter as tk
from PIL import Image, ImageTk


class VideoView(tk.Canvas):
    def __init__(self, parent):
        super().__init__(parent, bg="#111827", highlightthickness=1, highlightbackground="#374151")
        self.photo_image = None
        self.transform = None
        self.placeholder_id = None

        self.bind("<Configure>", self._on_resize)
        self.show_placeholder()

    def show_placeholder(self):
        self.photo_image = None
        self.transform = None
        self.delete("all")
        w, h = max(self.winfo_width(), 200), max(self.winfo_height(), 200)
        self.placeholder_id = self.create_text(
            w // 2, h // 2, text="Live video preview",
            fill="#d1d5db", font=("Segoe UI", 13), justify="center",
        )

    def render_rgb(self, rgb_frame, fw, fh):
        cw, ch = max(self.winfo_width(), 2), max(self.winfo_height(), 2)
        scale = min(cw / fw, ch / fh)
        dw, dh = max(1, int(fw * scale)), max(1, int(fh * scale))
        ox, oy = (cw - dw) // 2, (ch - dh) // 2
        self.transform = (scale, ox, oy, fw, fh)

        img = Image.fromarray(rgb_frame)
        if dw != fw or dh != fh:
            img = img.resize((dw, dh), Image.Resampling.BILINEAR)
        self.photo_image = ImageTk.PhotoImage(image=img)

        self.delete("frame")
        if self.placeholder_id is not None:
            self.delete(self.placeholder_id)
            self.placeholder_id = None
        self.create_image(ox, oy, anchor="nw", image=self.photo_image, tags="frame")

    def _on_resize(self, event):
        if self.photo_image is None and self.placeholder_id is not None:
            self.coords(self.placeholder_id, event.width // 2, event.height // 2)
