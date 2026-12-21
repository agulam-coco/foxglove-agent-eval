import threading, time
import foxglove

stop = threading.Event()

def sensor():
    seq = 0
    while not stop.is_set():
        foxglove.log("/imu", {"seq": seq, "ax": 0.0, "ay": 0.0, "az": 9.81})
        seq += 1
        time.sleep(0.01)

with foxglove.open_mcap("out.mcap", allow_overwrite=True):
    t = threading.Thread(target=sensor)
    t.start()
    time.sleep(1.0)
    stop.set()
    t.join()
