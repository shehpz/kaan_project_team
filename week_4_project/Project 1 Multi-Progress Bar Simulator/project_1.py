import tkinter as tk
from tkinter import ttk
import threading
#https://docs.python.org/3/library/tkinter.ttk.html
#https://docs.python.org/3/library/tkinter.html
#https://docs.python.org/3/library/threading.html
#https://github.com/dvlv/tkinter-by-example


class MultiProgressSimulator(tk.Tk):
    def __init__(self):
        super().__init__()
        # Set up the main window properties    
        self.title("Multi-Progress Bar Simulator")
        self.geometry("420x300")
        self.resizable(False, False)

        # Initialize threading event and state variables
        self.stop_event = threading.Event()
        self.is_running = False
        self.completed_count = 0

        # Define the configuration for each task with its name and delay
        self.tasks_config = [
            {"name": "Task 1 (Fast)", "delay": 0.03},
            {"name": "Task 2 (Medium)", "delay": 0.06},
            {"name": "Task 3 (Slow)", "delay": 0.10}
        ]

        self.progress_bars = []
        self.percent_labels = []

        self.create_widgets()

    # Create the GUI widgets for the application
    def create_widgets(self):
        title_label = tk.Label(
            self, text="Multi-Thread Progress Simulator", font=("Arial", 13, "bold")
        )
        title_label.pack(pady=(15, 10))

       # Create a row for each task with its name, progress bar, and percentage label
        for task in self.tasks_config:
            row_frame = tk.Frame(self)
            row_frame.pack(fill=tk.X, padx=25, pady=8)

            name_label = tk.Label(row_frame, text=task["name"], width=15, anchor="w", font=("Arial", 10))
            name_label.pack(side=tk.LEFT)

            progress_bar = ttk.Progressbar(
                row_frame, orient="horizontal", length=180, mode="determinate", maximum=100
            )
            progress_bar.pack(side=tk.LEFT, padx=8)

            percent_label = tk.Label(row_frame, text="0%", width=5, anchor="e", font=("Arial", 10, "bold"))
            percent_label.pack(side=tk.RIGHT)

            self.progress_bars.append(progress_bar)
            self.percent_labels.append(percent_label)

        
        button_frame = tk.Frame(self)
        button_frame.pack(pady=20)

        self.start_button = tk.Button(
            button_frame, text="Start All", font=("Arial", 10, "bold"),
            bg="#27ae60", fg="white", width=12, command=self.start_all_threads
        )
        self.start_button.grid(row=0, column=0, padx=10)

        self.reset_button = tk.Button(
            button_frame, text="Reset", font=("Arial", 10, "bold"),
            bg="#c0392b", fg="white", width=12, command=self.reset_all
        )
        self.reset_button.grid(row=0, column=1, padx=10)

    # Start all progress bar threads
    def start_all_threads(self):
        if self.is_running:
            return

        for bar, label in zip(self.progress_bars, self.percent_labels):
            bar["value"] = 0
            label.config(text="0%")

        self.stop_event.clear()
        self.is_running = True
        self.completed_count = 0
        self.start_button.config(state=tk.DISABLED)
        for index, task in enumerate(self.tasks_config):
            worker = threading.Thread(
                target=self.run_progress_worker,
                args=(index, task["delay"]),
                daemon=True
            )
            worker.start()

    # Worker function for each progress bar thread
    def run_progress_worker(self, bar_index, step_delay):
        for current_value in range(1, 101):
            # Wait for step_delay seconds; exit immediately if Reset triggers stop_event
            if self.stop_event.wait(step_delay):
                return

            
            self.after(0, self.update_progress_ui, bar_index, current_value)

        self.after(0, self.handle_thread_finished)

    # Update the progress bar and percentage label in the main thread
    def update_progress_ui(self, bar_index, value):
        if not self.stop_event.is_set():
            self.progress_bars[bar_index]["value"] = value
            self.percent_labels[bar_index].config(text=f"{value}%")

    # Handle the completion of a worker thread
    def handle_thread_finished(self):
        self.completed_count += 1
        if self.completed_count == len(self.tasks_config):
            self.is_running = False
            self.start_button.config(state=tk.NORMAL)

    # Reset all progress bars and labels back to 0%
    def reset_all(self):
        # Signal all active worker threads to terminate immediately
        self.stop_event.set()
        self.is_running = False
        self.completed_count = 0

        # Reset all progress bars and labels back to 0%
        for bar, label in zip(self.progress_bars, self.percent_labels):
            bar["value"] = 0
            label.config(text="0%")

        self.start_button.config(state=tk.NORMAL)


if __name__ == "__main__":
    app = MultiProgressSimulator()
    app.mainloop()