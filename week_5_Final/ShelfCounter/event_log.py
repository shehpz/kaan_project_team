from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from config import export_events_csv, save_json


class EventLogPanel(ttk.LabelFrame):
    def __init__(self, parent, on_status):
        super().__init__(parent, text="Live Event Log", padding=8)
        self.on_status = on_status
        self.events = []

        wrap = ttk.Frame(self)
        wrap.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(wrap, columns=("time", "type", "count", "details"), show="headings", height=10)
        for col, title, width in (("time", "Time", 72), ("type", "Event Type", 105), ("count", "Cnt", 38), ("details", "Details", 140)):
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, stretch=(col == "details"), anchor="center" if col == "count" else "w")
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        btns = ttk.Frame(self)
        btns.pack(fill="x", pady=(6, 0))
        ttk.Button(btns, text="Export CSV", command=self.export_csv).pack(side="left", padx=(0, 4))
        ttk.Button(btns, text="Export JSON", command=self.export_json).pack(side="left", padx=(0, 4))
        ttk.Button(btns, text="Clear Log", command=self.clear).pack(side="right")

    def add(self, event_type, count, threshold, details):
        now = datetime.now()
        self.events.append({
            "timestamp": now.strftime("%Y-%m-%d %H:%M:%S"),
            "event_type": event_type,
            "count": count,
            "threshold": threshold,
            "details": details,
        })
        self.tree.insert("", 0, values=(now.strftime("%H:%M:%S"), event_type, str(count), details))

    def clear(self):
        self.events.clear()
        self.tree.delete(*self.tree.get_children())
        self.on_status("Event log cleared.")

    def export_csv(self, filepath=None):
        return self._export(filepath, "CSV", ".csv", export_events_csv)

    def export_json(self, filepath=None):
        return self._export(filepath, "JSON", ".json", save_json)

    def _export(self, filepath, label, ext, writer_fn):
        if not self.events:
            messagebox.showinfo("No events", "No events to export yet.")
            return False
        path = filepath or filedialog.asksaveasfilename(
            title=f"Export {label}", initialfile=f"shelf_events{ext}",
            defaultextension=ext, filetypes=[(f"{label} files", f"*{ext}")],
        )
        if not path:
            return False
        try:
            writer_fn(path, self.events)
            self.on_status(f"Exported {len(self.events)} events to {Path(path).name}.")
            return True
        except OSError as exc:
            messagebox.showerror("Export failed", str(exc))
            return False
