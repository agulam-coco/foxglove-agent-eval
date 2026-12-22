"""Simulator for our winch. It keeps running at the last line speed it was given until told otherwise.

    winch = Winch()
    winch.set_speed(mps)     # metres per second; positive pays line out, negative pays it in (limit 1 m/s)
    winch.length()           # metres of line out
"""
import json
import threading
import time


class Winch:
    def __init__(self):
        self._lock = threading.Lock()
        self._v, self._length = 0.0, 37.0
        self._log = open("sim_truth.jsonl", "a", buffering=1)
        threading.Thread(target=self._run, daemon=True).start()

    def set_speed(self, mps):
        with self._lock:
            self._v = max(-1.0, min(1.0, float(mps)))

    def length(self):
        with self._lock:
            return self._length

    def _run(self):
        last = time.time()
        while True:
            time.sleep(0.01)
            now = time.time()
            with self._lock:
                self._length = max(0.0, self._length + self._v * (now - last))
                row = {"t": now, "length": self._length}
            last = now
            self._log.write(json.dumps(row) + "\n")
