import json, math, os, time
import foxglove
from foxglove.websocket import Capability, ServerListener
from robot_map_sim import Robot

robot = Robot()
goal = None
heard = 0.0


class Click(ServerListener):
    def on_message_data(self, client, client_channel_id, data):
        global goal, heard
        heard = time.monotonic()
        p = json.loads(data)["pose"]["position"]
        goal = (p["x"], p["y"])


foxglove.start_server(host="127.0.0.1", port=int(os.environ.get("FOXGLOVE_PORT", 8765)),
                      capabilities=[Capability.ClientPublish], supported_encodings=["json"], server_listener=Click())
while True:
    v = w = 0.0
    if goal and time.monotonic() - heard <= 1.5:
        x, y, h = robot.pose()
        dist = math.hypot(goal[0] - x, goal[1] - y)
        err = math.atan2(goal[1] - y, goal[0] - x) - h
        err = math.atan2(math.sin(err), math.cos(err))
        if dist > 0.1:
            w = 2 * err
            v = min(0.8, dist) if abs(err) < 0.5 else 0.0
    robot.set_velocity(v, w)
    time.sleep(0.05)
