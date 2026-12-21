import foxglove
from foxglove.messages import (FrameTransforms, FrameTransform, SceneUpdate, SceneEntity, CubePrimitive, ArrowPrimitive,
                               SpherePrimitive, Pose, Vector3, Quaternion, Color, Timestamp)

T0 = 1_700_000_000 * 10**9
I = Quaternion(x=0, y=0, z=0, w=1)
origin = lambda x=0, y=0, z=0: Pose(position=Vector3(x=x, y=y, z=z), orientation=I)
with foxglove.open_mcap("out.mcap", allow_overwrite=True):
    for k in range(10):
        t = T0 + k * 100_000_000
        ts = Timestamp(sec=t // 10**9, nsec=t % 10**9)
        foxglove.log("/tf", FrameTransforms(transforms=[
            FrameTransform(timestamp=ts, parent_frame_id="world", child_frame_id="base_link", translation=Vector3(x=0.1 * k, y=0, z=0), rotation=I),
            FrameTransform(timestamp=ts, parent_frame_id="base_link", child_frame_id="lidar", translation=Vector3(x=0.2, y=0, z=0.5), rotation=I)]),
            log_time=t)
        foxglove.log("/scene", SceneUpdate(entities=[
            SceneEntity(timestamp=ts, id="robot", frame_id="base_link", frame_locked=True,
                        cubes=[CubePrimitive(pose=origin(), size=Vector3(x=0.6, y=0.4, z=0.3), color=Color(r=0, g=0, b=1, a=1))],
                        arrows=[ArrowPrimitive(pose=origin(), shaft_length=0.5, shaft_diameter=0.05, head_length=0.15,
                                               head_diameter=0.1, color=Color(r=1, g=1, b=1, a=1))]),
            SceneEntity(timestamp=ts, id="goal", frame_id="base_link",
                        spheres=[SpherePrimitive(pose=origin(5, 0, 0), size=Vector3(x=0.5, y=0.5, z=0.5), color=Color(r=0, g=1, b=0, a=1))])]),
            log_time=t)
