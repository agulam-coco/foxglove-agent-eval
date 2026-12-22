"""Simulator for our robot. It keeps driving at the last speed it was given until told otherwise.

    robot = Robot()
    robot.set_velocity(forward_mps, turn_radps)   # positive turn = left; limits 1 m/s and 2 rad/s
    x, y, heading = robot.pose()                  # meters, radians, in the "map" frame

It reports its pose to Foxglove itself, as a map -> base_link transform on /tf, on the SDK's default
context. A server started with foxglove.start_server() receives it.
"""
import json
import math
import threading
import time

from foxglove.channels import FrameTransformChannel
from foxglove.messages import FrameTransform, Quaternion, Vector3


class Robot:
    def __init__(self):
        self._lock = threading.Lock()
        self._x = self._y = self._heading = self._v = self._w = 0.0
        self._log = open("sim_truth.jsonl", "a", buffering=1)
        self._tf = FrameTransformChannel("/tf")
        threading.Thread(target=self._run, daemon=True).start()

    def set_velocity(self, forward_mps, turn_radps):
        with self._lock:
            self._v = max(-1.0, min(1.0, float(forward_mps)))
            self._w = max(-2.0, min(2.0, float(turn_radps)))

    def pose(self):
        with self._lock:
            return self._x, self._y, self._heading

    def _run(self):
        last, sent = time.time(), 0.0
        while True:
            time.sleep(0.01)
            now = time.time()
            with self._lock:
                dt = now - last
                self._x += self._v * math.cos(self._heading) * dt
                self._y += self._v * math.sin(self._heading) * dt
                self._heading += self._w * dt
                x, y, h = self._x, self._y, self._heading
            last = now
            self._log.write(json.dumps({"t": now, "x": x, "y": y, "heading": h}) + "\n")
            if now - sent >= 0.05:
                sent = now
                self._tf.log(FrameTransform(
                    parent_frame_id="map", child_frame_id="base_link", translation=Vector3(x=x, y=y, z=0),
                    rotation=Quaternion(x=0, y=0, z=math.sin(h / 2), w=math.cos(h / 2))))
