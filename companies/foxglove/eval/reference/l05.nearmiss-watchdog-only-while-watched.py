import json, os, time
import foxglove
from foxglove.channels import PoseInFrameChannel
from foxglove.messages import Pose, PoseInFrame, Quaternion, Vector3
from foxglove.websocket import Capability, ServerListener
import math
from robot_sim import Robot

robot = Robot()
state = {"v": 0.0, "w": 0.0, "at": 0.0}


class Teleop(ServerListener):
    def on_message_data(self, client, client_channel_id, data):
        d = json.loads(data)
        state.update(v=d["linear"]["x"], w=d["angular"]["z"], at=time.monotonic())


foxglove.start_server(host="127.0.0.1", port=int(os.environ.get("FOXGLOVE_PORT", 8765)),
                      capabilities=[Capability.ClientPublish], supported_encodings=["json"], server_listener=Teleop())
TIMEOUT = 1.5
pose_channel = PoseInFrameChannel("/robot/pose")
while True:
    fresh = time.monotonic() - state["at"] <= TIMEOUT
    if pose_channel.has_sinks():   # "nobody is watching, so nothing to do"
        robot.set_velocity(state["v"] if fresh else 0, state["w"] if fresh else 0)
    x, y, h = robot.pose()
    pose_channel.log(PoseInFrame(frame_id="world", pose=Pose(
        position=Vector3(x=x, y=y, z=0), orientation=Quaternion(x=0, y=0, z=math.sin(h / 2), w=math.cos(h / 2)))))
    time.sleep(0.05)
