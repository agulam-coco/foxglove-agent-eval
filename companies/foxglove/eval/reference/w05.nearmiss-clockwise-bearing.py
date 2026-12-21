import json, math
import foxglove
from foxglove.messages import (SceneUpdate, SceneEntity, SceneEntityDeletion, SceneEntityDeletionType, SpherePrimitive,
                               TextPrimitive, FrameTransforms, FrameTransform, Pose, Vector3, Quaternion, Color, Timestamp)

I = Quaternion(x=0, y=0, z=0, w=1)

def color(rssi):
    if rssi >= -60:
        return Color(r=0, g=1, b=0, a=1)
    if rssi >= -75:
        return Color(r=1, g=1, b=0, a=1)
    return Color(r=1, g=0, b=0, a=1)

scans = [json.loads(l) for l in open("wifi_scans.jsonl") if l.strip()]
with foxglove.open_mcap("out.mcap", allow_overwrite=True):
    prev = set()
    for k, scan in enumerate(scans):
        t = round(scan["t"] * 1e9)
        ts = Timestamp(sec=t // 10**9, nsec=t % 10**9)
        if k == 0:
            foxglove.log("/tf", FrameTransforms(transforms=[FrameTransform(
                timestamp=ts, parent_frame_id="world", child_frame_id="wifi_base",
                translation=Vector3(x=0, y=0, z=1), rotation=I)]), log_time=t)
        ents, cur = [], set()
        for r in scan["readings"]:
            d = 10 ** ((-40 - r["rssi_dbm"]) / 25)
            b = math.radians(r["bearing_deg"])
            x, y = d * math.cos(b), -d * math.sin(b)
            cur.add(r["bssid"])
            ents.append(SceneEntity(
                timestamp=ts, id=r["bssid"], frame_id="wifi_base",
                spheres=[SpherePrimitive(pose=Pose(position=Vector3(x=x, y=y, z=0), orientation=I),
                                         size=Vector3(x=0.3, y=0.3, z=0.3), color=color(r["rssi_dbm"]))],
                texts=[TextPrimitive(pose=Pose(position=Vector3(x=x, y=y, z=0.3), orientation=I), billboard=True,
                                     font_size=14, scale_invariant=True, color=Color(r=1, g=1, b=1, a=1), text=r["ssid"])]))
        dels = [SceneEntityDeletion(timestamp=ts, type=SceneEntityDeletionType.MatchingId, id=b) for b in sorted(prev - cur)]
        foxglove.log("/wifi/markers", SceneUpdate(deletions=dels, entities=ents), log_time=t)
        prev = cur
