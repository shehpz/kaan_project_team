import tkinter as tk
import threading
import queue
#https://docs.python.org/3/library/tkinter.ttk.html
#https://docs.python.org/3/library/tkinter.html
#https://docs.python.org/3/library/queue.html
#https://docs.python.org/3/library/threading.html
#https://github.com/dvlv/tkinter-by-example

class ProducerConsumerCounter(tk.Tk):
    def __init__(self):
        super().__init__()

        # Set up the main window properties
        self.title("Producer-Consumer Counter")
        self.geometry("360x420")
        self.resizable(False, False)

        # Thread-safe queue for communication between producer and GUI consumer
        self.data_queue = queue.Queue()
        self.stop_event = threading.Event()
        self.is_running = False
        self.poll_after_id = None

        self.create_widgets()

    # Create the GUI widgets for the application
    def create_widgets(self):
        title_label = tk.Label(
            self, text="Producer-Consumer Counter", font=("Arial", 13, "bold")
        )
        title_label.pack(pady=(15, 5))

        # Label displaying the latest number consumed from the queue
        self.latest_number_label = tk.Label(
            self, text="Latest Number: -", font=("Arial", 12, "bold"), fg="#2980b9"
        )
        self.latest_number_label.pack(pady=5)

        # Listbox with scrollbar to display the incoming number stream
        list_frame = tk.Frame(self)
        list_frame.pack(padx=25, pady=10, fill=tk.BOTH, expand=True)

        scrollbar = tk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.number_listbox = tk.Listbox(
            list_frame, font=("Arial", 10), yscrollcommand=scrollbar.set
        )
        self.number_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.number_listbox.yview)

        # Control buttons: Start and Stop
        button_frame = tk.Frame(self)
        button_frame.pack(pady=15)

        self.start_button = tk.Button(
            button_frame, text="Start", font=("Arial", 10, "bold"),
            bg="#27ae60", fg="white", width=11, command=self.start_counter
        )
        self.start_button.grid(row=0, column=0, padx=8)

        self.stop_button = tk.Button(
            button_frame, text="Stop", font=("Arial", 10, "bold"),
            bg="#c0392b", fg="white", width=11, state=tk.DISABLED, command=self.stop_counter
        )
        self.stop_button.grid(row=0, column=1, padx=8)

    # Start the producer-consumer process
    def start_counter(self):
        if self.is_running:
            return

        # Clear previous UI entries and drain any leftover items in the queue
        self.number_listbox.delete(0, tk.END)
        self.latest_number_label.config(text="Latest Number: -")
        while not self.data_queue.empty():
            try:
                self.data_queue.get_nowait()
            except queue.Empty:
                break

        self.stop_event.clear()
        self.is_running = True
        self.start_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.NORMAL)

        
        producer_thread = threading.Thread(target=self.producer_worker, daemon=True)
        producer_thread.start()

        
        self.poll_queue()

    # Worker function for the producer thread
    def producer_worker(self):
        for number in range(1, 101):
            if self.stop_event.is_set():
                return

            self.data_queue.put(number)

            # Simulate production interval; exit immediately if Stop is pressed
            if self.stop_event.wait(0.15):
                return

        # Put sentinel value (None) to signal completion to the consumer
        self.data_queue.put(None)

    # Poll the queue for new items and update the GUI accordingly
    def poll_queue(self):
        """
        Main GUI consumer: reads available items from the queue every 200 ms
        and updates the Label and Listbox safely.
        """
        finished = False

        try:
            while True:
                item = self.data_queue.get_nowait()
                if item is None:
                    finished = True
                    break

                self.latest_number_label.config(text=f"Latest Number: {item}")
                self.number_listbox.insert(tk.END, f"Produced value: {item}")
                self.number_listbox.see(tk.END)
        except queue.Empty:
            pass

        if finished or self.stop_event.is_set():
            self.reset_controls()
        else:
            # Schedule next queue check after 200 ms
            self.poll_after_id = self.after(200, self.poll_queue)
    
    # Stop the producer-consumer process and reset the controls
    def stop_counter(self):
        if self.is_running:
            self.stop_event.set()
            if self.poll_after_id is not None:
                self.after_cancel(self.poll_after_id)
                self.poll_after_id = None
            self.reset_controls()

    # Reset the GUI controls to their initial state
    def reset_controls(self):
        self.is_running = False
        self.start_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)


if __name__ == "__main__":
    app = ProducerConsumerCounter()
    app.mainloop()