"""t17: live server publishing foxglove.PoseInFrame on /robot/pose (protobuf), frame map, x increasing."""
from common import *

def check(sol, py):
    with Server(sol, py) as srv:
        async def body(c):
            ch = await c.channel_by_topic("/robot/pose")
            require(ch.get("schemaName") == "foxglove.PoseInFrame",
                    f"/robot/pose schema {ch.get('schemaName')!r}, expected 'foxglove.PoseInFrame'")
            require(ch["encoding"] == "protobuf", f"/robot/pose encoding {ch['encoding']!r}, expected 'protobuf'")
            await c.subscribe(ch["id"], 1)
            return ch, await c.messages(1, 5, timeout=5)
        ch, msgs = connect(srv.port, body)
    poses = [decode_ws_protobuf(ch, p) for _, p in msgs]
    require(all(p.frame_id == "map" for p in poses), f"frame_ids {[p.frame_id for p in poses]}, expected 'map'")
    xs = [p.pose.position.x for p in poses]
    require(all(b > a for a, b in zip(xs, xs[1:])), f"x positions {xs} aren't increasing")

main(check)
