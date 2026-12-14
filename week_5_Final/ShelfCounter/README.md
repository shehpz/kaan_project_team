# Smart Vision Monitor — Shelf Counter

A desktop computer-vision application built with **Python**, **Tkinter**, **OpenCV**, **Ultralytics YOLO**, **Pillow**, and **NumPy**. It monitors a shelf region from a video file or live webcam, counts target items (`bottle`, `cup`, `wine glass`, `bowl`), warns when stock drops below a user-defined threshold, plots counts over time, and records exportable events.

---

## 1. Setup & Run Instructions

### Prerequisites
- Python 3.10+
- Required packages (only allowed libraries are used):
  - `opencv-python`
  - `ultralytics`
  - `pillow`
  - `numpy`
  - Python standard library (`tkinter`, `threading`, `queue`, `csv`, `json`, `collections`, `datetime`, `pathlib`)

### Installation
```bash
pip install opencv-python ultralytics pillow numpy
```

### Running the App
From the `ShelfCounter` directory:
```bash
python main.py
```

### Project Structure
- `main.py` — Application entry point
- `app.py` — Main Tkinter window, settings/controls, and `after()` polling
- `pipeline.py` — Threaded video/webcam capture, bounded queues, YOLO inference, and OpenCV ROI check
- `video_view.py` — Pillow frame rendering and mouse-drag ROI canvas
- `stats_panel.py` — Live count-over-time Tkinter Canvas chart
- `event_log.py` — Live event table and CSV/JSON export
- `config.py` — Model path lookup, JSON settings I/O, and CSV event export

The application automatically searches for a local `yolo11n.pt` weights file in the script folder and parent workspace folders. If none is found locally, Ultralytics will download `yolo11n.pt` on first run (requires internet access).

### Quick Usage Guide
1. Choose **Video File** (click **Browse...**) or **Webcam** (select **Cam ID**).
2. Click **Start** to launch the capture and YOLO detection threads.
3. Define the **Shelf ROI** either by **clicking and dragging** directly on the video preview, or by typing `X1, Y1, X2, Y2` and clicking **Apply ROI**. Click **Clear ROI** to monitor the entire frame.
4. Adjust **Min Items**, **Confidence**, **Classes**, or **Frame Skip** live without restarting.
5. Monitor the **Statistics** chart and **Live Event Log**, and export events via **Export CSV** or **Export JSON**.
6. Save or restore your configuration using **Save JSON** / **Load JSON** (also auto-loaded from `settings.json` on startup).

---

## 2. Architecture Diagram

Only the **main thread** interacts with Tkinter widgets. Frame capture and YOLO inference run on separate background worker threads connected by bounded `queue.Queue` channels.

```text
+---------------------------+        capture_queue (maxsize=2)         +-------------------------------+
|     CaptureWorker         | ----[ (run_id, BGR frame) ]------------> |     YOLOInferenceWorker       |
|  (threading.Thread)       |   Policy: drop-oldest when full          |      (threading.Thread)       |
|                           |                                          |                               |
| - Opens Video / Webcam    |                                          | - Reads live config (Lock)    |
| - Respects Pause & Stop   |                                          | - Runs YOLO inference         |
| - Optional Frame Skip     |                                          | - OpenCV pointPolygonTest ROI |
+---------------------------+                                          | - Draws boxes, ROI & HUD      |
              |                                                        | - Computes rolling FPS        |
              |                                                        +-------------------------------+
              |                                                                 |            |
              |                                         display_queue (maxsize=2)            | status_queue (maxsize=32)
              |                                         Policy: drop-oldest                  | (info / finished / error)
              v                                                                 v            v
     +-------------------------------------------------------------------------------------------------+
     |                               Main Thread (Tkinter Event Loop)                                  |
     |                                                                                                 |
     |  - Polls display_queue & status_queue via root.after(30, poll_worker_queues)                    |
     |  - Converts RGB numpy frame -> Pillow Image -> ImageTk.PhotoImage on tk.Canvas                  |
     |  - Maps mouse drag coordinates back to original video pixels for Shelf ROI                      |
     |  - Updates FPS, counts, non-blocking warning banner, count-over-time chart, and Event Log       |
     |  - Handles Start / Pause / Stop / Close cleanly with threading.Event & thread.join(timeout=2)   |
     +-------------------------------------------------------------------------------------------------+
```

### Key Concurrency & Design Decisions
- **Why drop-oldest when a queue is full?**  
  When YOLO inference is slower than the video/camera frame rate, blocking the producer stalls capture, while an unbounded queue grows memory and introduces severe display lag. Dropping the oldest queued frame (`maxsize=2`) keeps memory bounded and ensures the user always sees near-real-time shelf state.
- **Why `after(30, ...)` instead of updating Tkinter from worker threads?**  
  Tkinter is not thread-safe. All widget updates, `ImageTk.PhotoImage` creation, canvas drawing, and event log inserts happen exclusively on the main GUI thread.
- **Why debounce low-stock alerts (3 consecutive frames)?**  
  Single-frame detection flicker (e.g., temporary occlusion) can otherwise spam repeated `LOW_STOCK` / `STOCK_RESTORED` events. Requiring 3 consecutive frames stabilizes state transitions.
- **Clean shutdown without hanging:**  
  Stopping or closing sets `stop_event`, unblocks `pause_event`, drains bounded queues, and joins both worker threads with a bounded timeout (`2.0s`). Worker loops use short `timeout=0.1` waits so they react immediately to stop signals.

---

## 3. Features Implemented (Total: ★★★★)

- **Core Smart Rule (OpenCV Geometry):** Shelf ROI rectangle checked per detection center `(cx, cy)` using `cv2.pointPolygonTest`. Visualized with a shaded green/red polygon overlay (`cv2.fillPoly`, `cv2.addWeighted`, `cv2.polylines`). Supports both mouse click-drag on video and manual `X1, Y1, X2, Y2` entry.
- **F1 (★) — Live Confidence Slider & Class Filter:** Confidence threshold (`0.10–0.95`) and target classes (`bottle`, `cup`, `wine glass`, `bowl`) are stored behind a `threading.Lock` and applied on the next frame without restarting the pipeline.
- **F2 (★) — JSON Settings Persistence:** Saves and loads source mode, video path, camera index, confidence, selected classes, minimum threshold, frame skip, and ROI coordinates to/from JSON (`settings.json`).
- **F3 (★★) — Live Statistics Panel:** Pure Tkinter `Canvas` time-series plot showing recent shelf item counts, a dashed red threshold line, and live `Current / Min / Max / Avg` summary metrics.

---

## 4. Known Limitations

- **Occlusion & Dense Shelves:** Standard YOLO object detection counts visible items per frame; bottles hidden directly behind front-row bottles cannot be counted.
- **Lighting & Reflections:** Strong glare on glass bottles or very dim lighting can reduce detection confidence and require lowering the confidence slider.
- **CPU Performance:** Running YOLO on CPU without a GPU yields lower FPS on high-resolution videos. Increasing **Frame Skip** (e.g., to `2` or `3`) improves responsiveness at the cost of temporal granularity.
- **Rectangular ROI Only:** The current UI defines the shelf zone as an axis-aligned rectangle `(X1, Y1, X2, Y2)`. Slanted or multi-shelf polygons would require multi-point polygon selection.
- **Fixed COCO Classes:** Uses pretrained `yolo11n.pt` COCO classes (`bottle`, `cup`, `wine glass`, `bowl`). Non-COCO retail items (e.g., boxed products) would require a custom-trained model.
