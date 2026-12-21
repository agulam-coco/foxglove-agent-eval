import math, struct
import foxglove
from foxglove.messages import PointCloud, PackedElementField, PackedElementFieldNumericType, Pose, Vector3, Quaternion

F32 = PackedElementFieldNumericType.Float32
data = b"".join(struct.pack("<fff", 2 * math.cos(2 * math.pi * k / 100), 2 * math.sin(2 * math.pi * k / 100), 0.0)
                for k in range(100))
with foxglove.open_mcap("out.mcap", allow_overwrite=True):
    foxglove.log("/points", PointCloud(
        frame_id="lidar", pose=Pose(position=Vector3(x=0, y=0, z=0), orientation=Quaternion(x=0, y=0, z=0, w=1)),
        point_stride=12,
        fields=[PackedElementField(name=n, offset=4 * i, type=F32) for i, n in enumerate("xyz")],
        data=data))
