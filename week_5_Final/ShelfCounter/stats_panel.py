import tkinter as tk
from collections import deque
from tkinter import ttk


class StatsPanel(ttk.LabelFrame):
    def __init__(self, parent, max_points=120):
        super().__init__(parent, text="Statistics: Shelf Count Over Time", padding=8)
        self.history = deque(maxlen=max_points)
        self.threshold = 6
        self.summary_var = tk.StringVar(value="Cur: 0 | Min: 0 | Max: 0 | Avg: 0.0")

        ttk.Label(self, textvariable=self.summary_var, font=("Segoe UI", 9)).pack(
            anchor="w", pady=(0, 4)
        )
        self.canvas = tk.Canvas(
            self, height=135, bg="#ffffff", highlightthickness=1, highlightbackground="#d1d5db"
        )
        self.canvas.pack(fill="x")
        self.canvas.bind("<Configure>", lambda _e: self.redraw())

    def push(self, count, threshold):
        self.threshold = threshold
        self.history.append(count)
        self.redraw()

    def set_threshold(self, threshold):
        self.threshold = threshold
        self.redraw()

    def reset(self):
        self.history.clear()
        self.redraw()

    def redraw(self):
        c = self.canvas
        c.delete("all")
        w, h = max(c.winfo_width(), 260), max(c.winfo_height(), 120)
        left, right, top, bottom = 30, 10, 12, 18
        pw, ph = max(10, w - left - right), max(10, h - top - bottom)

        vals = list(self.history)
        if vals:
            self.summary_var.set(
                f"Cur: {vals[-1]} | Min: {min(vals)} | Max: {max(vals)} | Avg: {sum(vals) / len(vals):.1f}"
            )
        else:
            self.summary_var.set("Cur: 0 | Min: 0 | Max: 0 | Avg: 0.0")

        y_max = max(self.threshold + 2, (max(vals) + 1) if vals else self.threshold + 2)
        to_y = lambda v: top + ph - (v / y_max) * ph

        c.create_line(left, top, left, top + ph, fill="#9ca3af")
        c.create_line(left, top + ph, left + pw, top + ph, fill="#9ca3af")
        for tick in (0, y_max // 2, y_max):
            ty = to_y(tick)
            c.create_line(left, ty, left + pw, ty, fill="#f3f4f6")
            c.create_text(left - 6, ty, text=str(tick), anchor="e", fill="#6b7280", font=("Segoe UI", 8))

        ty = to_y(self.threshold)
        c.create_line(left, ty, left + pw, ty, fill="#dc2626", dash=(4, 3), width=1.5)
        c.create_text(
            left + pw - 2, max(top + 6, ty - 7), text=f"min={self.threshold}",
            anchor="e", fill="#dc2626", font=("Segoe UI", 8, "bold"),
        )

        if len(vals) >= 2:
            step = pw / (len(vals) - 1)
            pts = [coord for i, v in enumerate(vals) for coord in (left + i * step, to_y(v))]
            c.create_line(*pts, fill="#2563eb", width=2)
        elif len(vals) == 1:
            px, py = left + pw / 2, to_y(vals[0])
            c.create_oval(px - 3, py - 3, px + 3, py + 3, fill="#2563eb", outline="")
        else:
            c.create_text(
                left + pw / 2, top + ph / 2, text="Waiting for detections...",
                fill="#9ca3af", font=("Segoe UI", 9),
            )
