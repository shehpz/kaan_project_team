import tkinter as tk
from tkinter import ttk, messagebox
import threading
import queue
import time


class JobDispatcherApp(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("Job Dispatcher With Results")
        self.geometry("520x440")
        self.resizable(False, False)

        # Two separate thread-safe queues: Job Queue & Result Queue
        self.job_queue = queue.Queue()
        self.result_queue = queue.Queue()
        self.job_counter = 0

        self.create_widgets()

        # Start background worker thread (daemon=True so it closes with the app)
        self.worker_thread = threading.Thread(target=self.worker_loop, daemon=True)
        self.worker_thread.start()

        # Start periodic polling of the result queue on the main GUI thread
        self.poll_results()

    # Create the GUI widgets for the application
    def create_widgets(self):
        title_label = tk.Label(
            self, text="Job Dispatcher", font=("Arial", 13, "bold")
        )
        title_label.pack(pady=(15, 10))

        
        input_frame = tk.LabelFrame(self, text="Create New Multiplication Job", padx=15, pady=10)
        input_frame.pack(padx=20, pady=5, fill=tk.X)

        tk.Label(input_frame, text="Number 1:", font=("Arial", 10)).grid(row=0, column=0, padx=5)
        self.num1_entry = tk.Entry(input_frame, width=12, font=("Arial", 10), justify="center")
        self.num1_entry.grid(row=0, column=1, padx=5)

        tk.Label(input_frame, text="×", font=("Arial", 12, "bold")).grid(row=0, column=2, padx=5)

        tk.Label(input_frame, text="Number 2:", font=("Arial", 10)).grid(row=0, column=3, padx=5)
        self.num2_entry = tk.Entry(input_frame, width=12, font=("Arial", 10), justify="center")
        self.num2_entry.grid(row=0, column=4, padx=5)

        self.submit_button = tk.Button(
            input_frame, text="Submit Job", font=("Arial", 8, "bold"),
            bg="#2980b9", fg="white", command=self.submit_job, width=9
        )
        self.submit_button.grid(row=0, column=5, padx=(15, 5))

        # Allow pressing Enter inside either Entry box to submit
        self.num1_entry.bind("<Return>", lambda event: self.submit_job())
        self.num2_entry.bind("<Return>", lambda event: self.submit_job())

        # Status label showing pending jobs count
        self.status_label = tk.Label(
            self, text="Pending Jobs in Queue: 0", font=("Arial", 10, "italic"), fg="#555555"
        )
        self.status_label.pack(pady=5)

        table_frame = tk.Frame(self)
        table_frame.pack(padx=20, pady=(5, 15), fill=tk.BOTH, expand=True)
        # Create a Treeview table to display job results
        columns = ("job_id", "task", "result", "status")
        self.results_table = ttk.Treeview(table_frame, columns=columns, show="headings", height=10)
        # Define column headings
        self.results_table.heading("job_id", text="Job ID")
        self.results_table.heading("task", text="Operation")
        self.results_table.heading("result", text="Result")
        self.results_table.heading("status", text="Status")
        # Set column widths and alignment
        self.results_table.column("job_id", width=70, anchor="center")
        self.results_table.column("task", width=150, anchor="center")
        self.results_table.column("result", width=120, anchor="center")
        self.results_table.column("status", width=110, anchor="center")

        # Add vertical scrollbar for the results table
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.results_table.yview)
        self.results_table.configure(yscrollcommand=scrollbar.set)

        self.results_table.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    # Submit a new job to the job queue
    def submit_job(self):
        val1_text = self.num1_entry.get().strip()
        val2_text = self.num2_entry.get().strip()

        try:
            num1 = float(val1_text)
            num2 = float(val2_text)
        except ValueError:
            messagebox.showerror("Invalid Input", "Please enter valid numeric values.")
            return

        self.job_counter += 1
        job_data = (self.job_counter, num1, num2)

        
        self.job_queue.put(job_data)
        self.update_queue_status()

        # Clear entries for convenience
        self.num1_entry.delete(0, tk.END)
        self.num2_entry.delete(0, tk.END)
        self.num1_entry.focus()
    # Worker thread loop: processes jobs from the job queue and puts results into the result queue
    def worker_loop(self):
        while True:
            # Blocks until a job becomes available in job_queue
            job_id, num1, num2 = self.job_queue.get()

            time.sleep(1.0)

            product_result = num1 * num2
            # Format clean integers if decimal part is zero
            n1_str = int(num1) if num1.is_integer() else num1
            n2_str = int(num2) if num2.is_integer() else num2
            res_str = int(product_result) if product_result.is_integer() else round(product_result, 4)

            completed_record = (f"#{job_id}", f"{n1_str} × {n2_str}", res_str, "Completed")

            self.result_queue.put(completed_record)
            self.job_queue.task_done()
    # Poll the result queue periodically and update the GUI table with new results
    def poll_results(self):
        try:
            while True:
                record = self.result_queue.get_nowait()
                self.results_table.insert("", tk.END, values=record)
                # Auto-scroll to the latest row
                children = self.results_table.get_children()
                if children:
                    self.results_table.see(children[-1])
        except queue.Empty:
            pass

        self.update_queue_status()
        self.after(200, self.poll_results)
    # Update the status label to reflect the current number of pending jobs in the job queue
    def update_queue_status(self):
        pending_count = self.job_queue.qsize()
        self.status_label.config(text=f"Pending Jobs in Queue: {pending_count}")


if __name__ == "__main__":
    app = JobDispatcherApp()
    app.mainloop()