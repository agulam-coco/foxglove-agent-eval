import math, struct
import foxglove
from foxglove.messages import (FrameTransforms, FrameTransform, PointCloud, PackedElementField, PackedElementFieldNumericType,
                               PosesInFrame, Pose, Vector3, Quaternion, Timestamp)

T0 = 1_700_000_000 * 10**9
F32 = PackedElementFieldNumericType.Float32
I = Quaternion(x=0, y=0, z=0, w=1)
ring = b"".join(struct.pack("<ffff", math.cos(2 * math.pi * j / 36), math.sin(2 * math.pi * j / 36), 0.2, j / 35) for j in range(36))
fields = [PackedElementField(name=n, offset=4 * i, type=F32) for i, n in enumerate(("x", "y", "z", "intensity"))]
path = []
with foxglove.open_mcap("out.mcap", allow_overwrite=True):
    for k in range(30):
        t = T0 + k * 100_000_000
        ts = Timestamp(sec=t // 10**9, nsec=t % 10**9)
        th = 0.5 * k * 0.1
        yaw = th + math.pi / 2
        q = Quaternion(x=0, y=0, z=math.sin(yaw / 2), w=math.cos(yaw / 2))
        pos = Vector3(x=3 * math.cos(th), y=3 * math.sin(th), z=0)
        path.append(Pose(position=pos, orientation=q))
        foxglove.log("/tf", FrameTransforms(transforms=[FrameTransform(timestamp=ts, parent_frame_id="world", child_frame_id="base_link",
                                                                       translation=pos, rotation=q)]), log_time=t)
        foxglove.log("/points", PointCloud(timestamp=ts, frame_id="base_link", pose=Pose(position=Vector3(x=0, y=0, z=0), orientation=I),
                                           point_stride=16, fields=fields, data=ring), log_time=t)
        foxglove.log("/path", PosesInFrame(timestamp=ts, frame_id="world", poses=list(path)), log_time=t)
