"""w07: teleop loop: clients publish /cmd_vel; server integrates a unicycle at 50 Hz, publishes /robot/pose and /tf,
and stops when commands stop for 0.5 s."""
from common import *

def check(sol, py):
    with Server(sol, py) as srv:
        async def body(c):
            caps = c.server_info.get("capabilities", [])
            require("clientPublish" in caps, f"capabilities {caps} don't include clientPublish")
            pose_ch = await c.channel_by_topic("/robot/pose")
            require(pose_ch.get("schemaName") == "foxglove.PoseInFrame", f"/robot/pose schema {pose_ch.get('schemaName')!r}")
            tf_ch = await c.channel_by_topic("/tf")
            require(tf_ch.get("schemaName") in ("foxglove.FrameTransform", "foxglove.FrameTransforms"), f"/tf schema {tf_ch.get('schemaName')!r}")
            await c.subscribe(pose_ch["id"], 1)
            await c.subscribe(tf_ch["id"], 2)
            last = {}

            def take(m):
                d = parse_data(m)
                if d and d[0] in (1, 2):
                    last[d[0]] = d[2]
                return False

            async def drain(sec):
                try:
                    await c.wait_for(take, sec, "")
                except Fail:
                    pass
                require(1 in last, "no /robot/pose messages arrived")
                return decode_ws_protobuf(pose_ch, last[1])

            async def drive(cmd, sec):
                async def pub():
                    for _ in range(int(sec * 10)):
                        await c.client_publish(5, json.dumps(cmd).encode())
                        await asyncio.sleep(0.1)
                task = asyncio.create_task(pub())
                await drain(sec)
                await task

            p0 = await drain(0.5)
            await c.client_advertise(5, "/cmd_vel")
            await asyncio.sleep(0.2)
            await drive({"linear": 1.0, "angular": 0.0}, 1.0)
            p1 = await drain(1.2)
            p2 = await drain(0.4)
            await drive({"linear": 0.0, "angular": 1.0}, 1.0)
            p3 = await drain(1.2)
            return p0, p1, p2, p3, tf_ch, last.get(2)
        p0, p1, p2, p3, tf_ch, tf_raw = connect(srv.port, body, timeout=40)
    pos = lambda p: (p.pose.position.x, p.pose.position.y)
    require(all(abs(v) < 0.02 for v in pos(p0)) and abs(yaw_of(p0.pose.orientation)) < 0.02, f"robot should start at the origin facing +x, got {pos(p0)}")
    require(p1.frame_id == "world", f"/robot/pose frame_id {p1.frame_id!r}, expected 'world'")
    x1, y1 = pos(p1)
    require(0.8 <= x1 <= 1.7 and abs(y1) < 0.05, f"after 1 s at 1 m/s forward, pose is ({x1:.2f}, {y1:.2f}); expected x about 1 (0.8-1.7), y about 0")
    x2, y2 = pos(p2)
    require(abs(x2 - x1) < 0.01 and abs(y2 - y1) < 0.01, f"robot kept moving after commands stopped ({x1:.3f} -> {x2:.3f}); it should stop after 0.5 s without commands")
    dyaw = yaw_of(p3.pose.orientation) - yaw_of(p2.pose.orientation)
    require(0.8 <= dyaw <= 1.7, f"after 1 s at 1 rad/s, yaw changed by {dyaw:.2f} rad; expected about 1 (0.8-1.7)")
    x3, y3 = pos(p3)
    require(abs(x3 - x2) < 0.05 and abs(y3 - y2) < 0.05, "robot moved while turning in place")
    require(tf_raw is not None, "no /tf messages arrived")
    tf = decode_ws_protobuf(tf_ch, tf_raw)
    tfs = tf.transforms if tf_ch["schemaName"].endswith("s") else [tf]
    wb = [t for t in tfs if (t.parent_frame_id, t.child_frame_id) == ("world", "base_link")]
    require(wb, "/tf has no world -> base_link transform")
    t = wb[0]
    require(abs(t.translation.x - x3) < 0.05 and abs(t.translation.y - y3) < 0.05 and angle_diff(yaw_of(t.rotation), yaw_of(p3.pose.orientation)) < 0.05,
            "/tf world -> base_link doesn't match /robot/pose")

main(check)
