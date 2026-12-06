import queue
import threading
import time


is_kuyrugu = queue.Queue()

def uretici():
    for i in range(1, 4):
        print(f"Üretici -> Görev-{i} kuyruğa bırakıldı.")
        is_kuyrugu.put(f"Görev-{i}")
        time.sleep(1)

def tuketici():
    while True:
        # Kuyruktan sıradaki işi al
        gelen_is = is_kuyrugu.get()
        print(f"Tüketici <- {gelen_is} alındı ve işleniyor!")
        is_kuyrugu.task_done()


threading.Thread(target=tuketici, daemon=True).start()


uretici()
time.sleep(1)