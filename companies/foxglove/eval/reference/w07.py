import json, math, os, threading, time
import foxglove
from foxglove.messages import PoseInFrame, Pose, Vector3, Quaternion, FrameTransforms, FrameTransform, Timestamp
from foxglove.websocket import Capability, ServerListener

lock = threading.Lock()
cmd = {"v": 0.0, "w": 0.0, "at": 0.0}

class Teleop(ServerListener):
    def __init__(self):
        self.topics = {}

    def on_client_advertise(self, client, channel):
        self.topics[(client.id, channel.id)] = channel.topic

    def on_message_data(self, client, client_channel_id, data):
        if self.topics.get((client.id, client_channel_id)) != "/cmd_vel":
            return
        d = json.loads(data)
        with lock:
            cmd.update(v=float(d.get("linear", 0)), w=float(d.get("angular", 0)), at=time.monotonic())

foxglove.start_server(host="127.0.0.1", port=int(os.environ.get("FOXGLOVE_PORT", 8765)),
                      capabilities=[Capability.ClientPublish], supported_encodings=["json"], server_listener=Teleop())
x = y = th = 0.0
dt = 0.02
nxt = time.monotonic()
while True:
    with lock:
        fresh = time.monotonic() - cmd["at"] <= 0.5
        v, w = (cmd["v"], cmd["w"]) if fresh else (0.0, 0.0)
    x += v * math.cos(th) * dt
    y += v * math.sin(th) * dt
    th += w * dt
    now = time.time_ns()
    ts = Timestamp(sec=now // 10**9, nsec=now % 10**9)
    q = Quaternion(x=0, y=0, z=math.sin(th / 2), w=math.cos(th / 2))
    foxglove.log("/robot/pose", PoseInFrame(timestamp=ts, frame_id="world", pose=Pose(position=Vector3(x=x, y=y, z=0), orientation=q)))
    foxglove.log("/tf", FrameTransforms(transforms=[FrameTransform(timestamp=ts, parent_frame_id="world", child_frame_id="base_link",
                                                                   translation=Vector3(x=x, y=y, z=0), rotation=q)]))
    nxt += dt
    time.sleep(max(0, nxt - time.monotonic()))
