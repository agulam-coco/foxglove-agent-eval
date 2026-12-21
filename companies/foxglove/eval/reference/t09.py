import foxglove
from foxglove.messages import SceneUpdate, SceneEntity, CubePrimitive, Pose, Vector3, Quaternion, Color

with foxglove.open_mcap("out.mcap", allow_overwrite=True):
    foxglove.log("/scene", SceneUpdate(entities=[SceneEntity(
        id="box1", frame_id="base_link",
        cubes=[CubePrimitive(pose=Pose(position=Vector3(x=1, y=0, z=0.5), orientation=Quaternion(x=0, y=0, z=0, w=1)),
                             size=Vector3(x=1, y=2, z=3), color=Color(r=1, g=0, b=0, a=1))])]))
