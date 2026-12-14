import tkinter as tk
from PIL import Image, ImageTk


class VideoView(tk.Canvas):
    def __init__(self, parent, on_roi_selected):
        super().__init__(parent, bg="#111827", highlightthickness=1, highlightbackground="#374151")
        self.on_roi_selected = on_roi_selected
        self.photo_image = None
        self.transform = None
        self.drag_start = None
        self.drag_rect_id = None
        self.placeholder_id = None

        self.bind("<ButtonPress-1>", self._on_down)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_up)
        self.bind("<Configure>", self._on_resize)
        self.show_placeholder()

    def show_placeholder(self):
        self.photo_image = None
        self.transform = None
        self.delete("all")
        w, h = max(self.winfo_width(), 200), max(self.winfo_height(), 200)
        self.placeholder_id = self.create_text(
            w // 2, h // 2, text="Live video preview\n(Drag on video to set Shelf ROI)",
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
        if self.drag_rect_id:
            self.tag_raise(self.drag_rect_id)

    def canvas_to_frame(self, cx, cy):
        if not self.transform:
            return None
        scale, ox, oy, fw, fh = self.transform
        if scale <= 0:
            return None
        fx = max(0, min(fw - 1, int(round((cx - ox) / scale))))
        fy = max(0, min(fh - 1, int(round((cy - oy) / scale))))
        return fx, fy

    def _on_resize(self, event):
        if self.photo_image is None and self.placeholder_id is not None:
            self.coords(self.placeholder_id, event.width // 2, event.height // 2)

    def _on_down(self, event):
        if self.transform is None:
            return
        self.drag_start = (event.x, event.y)
        if self.drag_rect_id:
            self.delete(self.drag_rect_id)
            self.drag_rect_id = None

    def _on_drag(self, event):
        if self.drag_start is None:
            return
        x0, y0 = self.drag_start
        if self.drag_rect_id is None:
            self.drag_rect_id = self.create_rectangle(
                x0, y0, event.x, event.y, outline="#facc15", width=2, dash=(6, 4)
            )
        else:
            self.coords(self.drag_rect_id, x0, y0, event.x, event.y)

    def _on_up(self, event):
        if self.drag_start is None:
            return
        x0, y0 = self.drag_start
        self.drag_start = None
        if self.drag_rect_id:
            self.delete(self.drag_rect_id)
            self.drag_rect_id = None
        p1, p2 = self.canvas_to_frame(x0, y0), self.canvas_to_frame(event.x, event.y)
        if p1 and p2:
            left, right = sorted((p1[0], p2[0]))
            top, bottom = sorted((p1[1], p2[1]))
            if right - left >= 10 and bottom - top >= 10:
                self.on_roi_selected((left, top, right, bottom))
