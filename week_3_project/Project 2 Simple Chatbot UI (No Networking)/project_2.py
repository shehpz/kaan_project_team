# I used the tkinter tutorial github repo on source. 
# https://docs.python.org/3/library/tkinter.html
# https://docs.python.org/3/library/threading.html


import tkinter as tk
import time
import threading

class ChatBotUI(tk.Tk):
    def __init__(self):
        super().__init__()
        # Initialize the main window
        self.title("Simple Chatbot UI")
        self.geometry("400x500")

        # Create a text area for chat display
        self.chat_display = tk.Text(self, state='disabled', wrap='word')
        self.chat_display.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)

        # Create an entry box for user input
        self.user_input = tk.Entry(self)
        self.user_input.pack(padx=10, pady=10, fill=tk.X)

        # Create a send button
        self.send_button = tk.Button(self, text="Send", command=self.send_message)
        self.send_button.pack(padx=10, pady=10)

    # Create a method to send the message. This method will get the user input, display it in the chat area, and then start a thread to handle the bot's response.
    def send_message(self):
        user_message = self.user_input.get()
        if user_message:
            self.display_message(f"You: {user_message}")
            # Clear the entry box after sending the message
            self.user_input.delete(0, tk.END)
            # Start a thread to handle bot response
            threading.Thread(target=self.bot_response, args=(user_message,), daemon=True).start()
    # Create a method to handle the bot's response. This method will simulate a delay and then display the bot's response in the chat area.
    def bot_response(self, user_message):
        time.sleep(1)  # delay
        bot_message = f"Bot: You said '{user_message}'"
        self.display_message(bot_message)
    # Create a method to display messages in the chat area. This method will enable the text area, insert the message, and then disable it again to prevent user editing.
    def display_message(self, message):
        self.chat_display.config(state='normal')
        self.chat_display.insert(tk.END, message + "\n")
        self.chat_display.config(state='disabled')
        self.chat_display.see(tk.END)
        
        
if __name__ == "__main__":
    app = ChatBotUI()
    app.mainloop()