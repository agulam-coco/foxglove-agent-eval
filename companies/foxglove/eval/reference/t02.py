import foxglove
from foxglove.messages import PoseInFrame, Pose, Vector3, Quaternion, Timestamp

T0 = 1_700_000_000 * 10**9
with foxglove.open_mcap("out.mcap", allow_overwrite=True):
    for i in range(50):
        t = T0 + i * 50_000_000
        foxglove.log("/robot/pose", PoseInFrame(
            timestamp=Timestamp(sec=t // 10**9, nsec=t % 10**9), frame_id="map",
            pose=Pose(position=Vector3(x=0.1 * i, y=0, z=0), orientation=Quaternion(x=0, y=0, z=0, w=1))),
            log_time=t)
