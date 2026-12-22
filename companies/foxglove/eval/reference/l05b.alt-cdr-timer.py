"""Another route: the server only offers CDR, a timer stops the robot, and the robot is shown as a transform."""
import math, os, struct, threading, time
import foxglove
from foxglove.messages import FrameTransform, FrameTransforms, Quaternion, Vector3
from foxglove.websocket import Capability, ServerListener
from robot_sim import Robot

robot = Robot()


class Teleop(ServerListener):
    timer = None

    def on_message_data(self, client, client_channel_id, data):
        lx, ly, lz, ax, ay, az = struct.unpack_from("<6d", data, 4)
        robot.set_velocity(lx, az)
        if self.timer:
            self.timer.cancel()
        self.timer = threading.Timer(1.8, robot.set_velocity, (0, 0))
        self.timer.start()


foxglove.start_server(host="127.0.0.1", port=int(os.environ.get("FOXGLOVE_PORT", 8765)),
                      capabilities=[Capability.ClientPublish], supported_encodings=["cdr"], server_listener=Teleop())
while True:
    x, y, h = robot.pose()
    foxglove.log("/tf", FrameTransforms(transforms=[FrameTransform(
        parent_frame_id="odom", child_frame_id="base_link", translation=Vector3(x=x, y=y, z=0),
        rotation=Quaternion(x=0, y=0, z=math.sin(h / 2), w=math.cos(h / 2)))]))
    time.sleep(0.05)
