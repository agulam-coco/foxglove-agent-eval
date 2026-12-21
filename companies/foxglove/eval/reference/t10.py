import foxglove
from foxglove.messages import FrameTransforms, FrameTransform, Vector3, Quaternion

I = Quaternion(x=0, y=0, z=0, w=1)
with foxglove.open_mcap("out.mcap", allow_overwrite=True):
    for i in range(10):
        foxglove.log("/tf", FrameTransforms(transforms=[
            FrameTransform(parent_frame_id="world", child_frame_id="base_link",
                           translation=Vector3(x=0.5 * i, y=0, z=0), rotation=I),
            FrameTransform(parent_frame_id="base_link", child_frame_id="lidar",
                           translation=Vector3(x=0, y=0, z=1.2), rotation=I)]))
