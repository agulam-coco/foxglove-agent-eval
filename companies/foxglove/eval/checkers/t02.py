"""t02: 50 PoseInFrame on /robot/pose in frame map, x = 0.1*i, identity rotation, 20 Hz log times."""
from common import *

T0 = 1_700_000_000 * 10**9

def check(sol, py):
    run_script(sol, py)
    m = Mcap("out.mcap")
    m.expect_typed("/robot/pose", "foxglove.PoseInFrame")
    msgs = sorted(m.decoded("/robot/pose"), key=lambda x: x[0])
    require(len(msgs) == 50, f"/robot/pose has {len(msgs)} messages, expected 50")
    for i, (lt, msg) in enumerate(msgs):
        want = T0 + i * 50_000_000
        require(lt == want, f"message {i}: log_time {lt}, expected {want}")
        require(stamp_ns(msg.timestamp) == want, f"message {i}: timestamp field doesn't match log_time")
        require(msg.frame_id == "map", f"message {i}: frame_id {msg.frame_id!r}, expected 'map'")
        p = msg.pose.position
        require(close(p.x, 0.1 * i, 1e-9) and close(p.y, 0) and close(p.z, 0),
                f"message {i}: position ({p.x}, {p.y}, {p.z}), expected ({0.1*i}, 0, 0)")
        require(quat_equal(msg.pose.orientation, 0, 0, 0, 1),
                f"message {i}: orientation is not identity (got w={msg.pose.orientation.w})")

main(check)
