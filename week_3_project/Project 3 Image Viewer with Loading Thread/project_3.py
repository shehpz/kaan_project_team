#1. Open Image button
#2. Thread loads the image from disk with input from an entry field
#3. Show “Loading…” during load
#4. Display the image when done

#Expected Output:
#A window that shows “Loading…” while the selected image is read by a thread and displays
#the image once loading is finished.

import tkinter as tk
from tkinter import filedialog
import threading
import time

