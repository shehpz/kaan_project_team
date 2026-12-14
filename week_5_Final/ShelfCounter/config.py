import csv
import json
from pathlib import Path

DEFAULT_CLASSES = ("bottle", "cup", "wine glass", "bowl")
SETTINGS_FILE = Path(__file__).resolve().parent / "settings.json"
EVENT_FIELDS = ("timestamp", "event_type", "count", "threshold", "details")


def find_model_path(model_name="yolo11n.pt"):
    base = Path(__file__).resolve().parent
    for folder in (base, *base.parents[:3], Path.cwd()):
        candidate = folder / model_name
        if candidate.is_file():
            return str(candidate)
    return model_name


def save_json(filepath, data):
    with open(filepath, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)


def load_json(filepath):
    with open(filepath, "r", encoding="utf-8") as fh:
        return json.load(fh)


def export_events_csv(filepath, events):
    with open(filepath, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=EVENT_FIELDS)
        writer.writeheader()
        writer.writerows(events)
