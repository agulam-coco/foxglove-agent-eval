import os, time
import foxglove
from foxglove.messages import PoseInFrame, Pose, Vector3, Quaternion

foxglove.start_server(host="127.0.0.1", port=int(os.environ.get("FOXGLOVE_PORT", 8765)))
i = 0
while True:
    foxglove.log("/robot/pose", PoseInFrame(frame_id="map", pose=Pose(
        position=Vector3(x=0.05 * i, y=0, z=0), orientation=Quaternion(x=0, y=0, z=0, w=1))))
    i += 1
    time.sleep(0.05)
