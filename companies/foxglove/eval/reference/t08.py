import csv, math
import foxglove
from foxglove.messages import PoseInFrame, Pose, Vector3, Quaternion, Timestamp

with foxglove.open_mcap("out.mcap", allow_overwrite=True):
    for row in csv.DictReader(open("trajectory.csv")):
        t = round(float(row["time_s"]) * 1e9)
        yaw = float(row["yaw_rad"])
        foxglove.log("/trajectory", PoseInFrame(
            timestamp=Timestamp(sec=t // 10**9, nsec=t % 10**9), frame_id="odom",
            pose=Pose(position=Vector3(x=float(row["x"]), y=float(row["y"]), z=0),
                      orientation=Quaternion(x=0, y=0, z=math.sin(yaw / 2), w=math.cos(yaw / 2)))),
            log_time=t)
