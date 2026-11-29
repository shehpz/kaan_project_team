# I used the tkinter tutorial github repo on source. 
# https://docs.python.org/3/library/tkinter.html
import tkinter as tk

class Root(tk.Tk):
    def __init__(self):
        super().__init__()
        
        # Initialize the main window
        self.title("Countdown Timer")
        self.geometry("300x300")
        # Initialize the countdown ID
        self.countdown_after_id = None
        
        # Create the widgets
        self.create_widgets()

    # we can create a method to create the widgets and pack them into the window.
    def create_widgets(self):
        self.title_label = tk.Label(self, text="Enter countdown time (seconds):")
        self.title_label.pack(pady=10)

        self.entry = tk.Entry(self)
        self.entry.pack(pady=10)

        self.start_button = tk.Button(self, text="Start", command=self.start_countdown)
        self.start_button.pack(pady=5)

        self.stop_button = tk.Button(self, text="Stop", command=self.stop_countdown)
        self.stop_button.pack(pady=5)

        self.reset_button = tk.Button(self, text="Reset", command=self.reset_countdown)
        self.reset_button.pack(pady=5)

        self.time_label = tk.Label(self, text="")
        self.time_label.pack(pady=10)
        
    # we can create a method to start the countdown. This method will get the value from the entry widget, convert it to an integer, and start the countdown.    
    def start_countdown(self):
        try:
            self.seconds = int(self.entry.get())
            if self.countdown_after_id is not None:
                self.after_cancel(self.countdown_after_id)
                self.countdown_after_id = None
            self.countdown()
        except ValueError:
            self.time_label.config(text="Please enter a valid number.")
            
    # we can create a method to handle the countdown. This method will update the time label every second until the countdown reaches zero.        
    def countdown(self):
        if self.seconds > 0:
            self.time_label.config(text=f"Time left: {self.seconds} seconds")
            self.seconds -= 1
            self.countdown_after_id = self.after(1000, self.countdown)
        else:
            self.countdown_after_id = None
            self.time_label.config(text="Countdown finished!")
    
    # we can create a method to reset the countdown. This method will cancel any ongoing countdown and reset the time label and entry widget. 
    def reset_countdown(self):
        if self.countdown_after_id is not None:
            self.after_cancel(self.countdown_after_id)
            self.countdown_after_id = None
        self.time_label.config(text="")
        self.entry.delete(0, tk.END)
    
    # we can create a method to stop the countdown. This method will cancel any ongoing countdown and update the time label to indicate that the countdown has been stopped.    
    def stop_countdown(self):
        if self.countdown_after_id is None:
            return
        self.after_cancel(self.countdown_after_id)
        self.countdown_after_id = None
        self.time_label.config(text="Countdown stopped.")
    

if __name__ == "__main__":
    app = Root()
    app.mainloop()