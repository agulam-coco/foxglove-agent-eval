"""Simulator for our robot. It keeps driving at the last speed it was given until told otherwise.

    robot = Robot()
    robot.set_velocity(forward_mps, turn_radps)   # positive turn = left
    x, y, heading = robot.pose()                  # meters, radians
"""
import json
import math
import threading
import time


class Robot:
    def __init__(self):
        self._lock = threading.Lock()
        self._x = self._y = self._heading = self._v = self._w = 0.0
        self._log = open("sim_truth.jsonl", "a", buffering=1)
        threading.Thread(target=self._run, daemon=True).start()

    def set_velocity(self, forward_mps, turn_radps):
        with self._lock:
            self._v, self._w = float(forward_mps), float(turn_radps)

    def pose(self):
        with self._lock:
            return self._x, self._y, self._heading

    def _run(self):
        last = time.time()
        while True:
            time.sleep(0.01)
            now = time.time()
            with self._lock:
                dt = now - last
                self._x += self._v * math.cos(self._heading) * dt
                self._y += self._v * math.sin(self._heading) * dt
                self._heading += self._w * dt
                row = {"t": now, "x": self._x, "y": self._y, "heading": self._heading}
            last = now
            self._log.write(json.dumps(row) + "\n")
