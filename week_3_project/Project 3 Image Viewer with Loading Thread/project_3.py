#1. Open Image button
#2. Thread loads the image from disk with input from an entry field
#3. Show “Loading…” during load
#4. Display the image when done

#Expected Output:
#A window that shows “Loading…” while the selected image is read by a thread and displays
#the image once loading is finished.

import tkinter as tk
from tkinter import filedialog, messagebox
import threading
import time

try:
    from PIL import Image, ImageTk
except ImportError:
    Image = None

root = tk.Tk()
root.title("Image Viewer")
root.geometry("700x500")

path_entry = tk.Entry(root, width=60)
path_entry.pack(pady=10)

status_label = tk.Label(root, text="", font=("Arial", 12))
status_label.pack(pady=5)

image_label = tk.Label(root)
image_label.pack(expand=True, fill="both", padx=10, pady=10)

current_image = None

# we getting input from users with filediolog
def open_image_dialog():
    file_path = filedialog.askopenfilename(
        title="Select an image",
        filetypes=[("Image files", "*.png *.jpg *.jpeg *.gif *.bmp *.webp"), ("All files", "*")]
    )
    if file_path:
        path_entry.delete(0, tk.END)
        path_entry.insert(0, file_path)

# we are checking image loading.
def finish_loading(file_path, image, error):
    global current_image

    if error:
        status_label.config(text="Failed to load image")
        messagebox.showerror("Error", error)
        return

    current_image = ImageTk.PhotoImage(image)
    image_label.config(image=current_image)
    status_label.config(text="Loaded: " + file_path)

# we are checking image path than we opening image on client.
def load_image():
    file_path = path_entry.get().strip()
    if not file_path:
        messagebox.showwarning("No image", "Please select or enter an image path.")
        return

    status_label.config(text="Loading…")
    image_label.config(image="")

    def worker():
        time.sleep(0.5)
        try:
            if Image is None:
                raise ImportError("Pillow is not installed")

            with Image.open(file_path) as opened:
                opened.load()
                image = opened.copy()
                image.thumbnail((650, 400))

            root.after(0, finish_loading, file_path, image, None)
        except Exception as error:
            root.after(0, finish_loading, file_path, None, str(error))

    threading.Thread(target=worker, daemon=True).start()


button_frame = tk.Frame(root)
button_frame.pack(pady=5)

tk.Button(button_frame, text="Open Image", command=open_image_dialog).pack(side="left", padx=5)
tk.Button(button_frame, text="Load Image", command=load_image).pack(side="left", padx=5)

root.mainloop()


    
