"""t10: 10 FrameTransforms on /tf, each with world->base_link (x = 0.5*i) and base_link->lidar (z = 1.2)."""
from common import *

def check(sol, py):
    run_script(sol, py)
    m = Mcap("out.mcap")
    m.expect_typed("/tf", "foxglove.FrameTransforms")
    msgs = sorted(m.decoded("/tf"), key=lambda x: x[0])
    require(len(msgs) == 10, f"/tf has {len(msgs)} messages, expected 10")
    for i, (_, ft) in enumerate(msgs):
        tfs = {(t.parent_frame_id, t.child_frame_id): t for t in ft.transforms}
        require(set(tfs) == {("world", "base_link"), ("base_link", "lidar")},
                f"message {i}: transforms are {sorted(tfs)}, expected world->base_link and base_link->lidar")
        a, b = tfs[("world", "base_link")], tfs[("base_link", "lidar")]
        require(close(a.translation.x, 0.5 * i) and close(a.translation.y, 0) and close(a.translation.z, 0),
                f"message {i}: world->base_link translation wrong (x={a.translation.x}, expected {0.5*i})")
        require(close(b.translation.x, 0) and close(b.translation.y, 0) and close(b.translation.z, 1.2),
                f"message {i}: base_link->lidar translation wrong (z={b.translation.z}, expected 1.2)")
        for t in (a, b):
            require(quat_equal(t.rotation, 0, 0, 0, 1), f"message {i}: {t.parent_frame_id}->{t.child_frame_id} rotation isn't identity")

main(check)
