"""t09: one SceneUpdate on /scene with entity box1 holding one red 1x2x3 cube at (1, 0, 0.5)."""
from common import *

def check(sol, py):
    run_script(sol, py)
    m = Mcap("out.mcap")
    m.expect_typed("/scene", "foxglove.SceneUpdate")
    msgs = m.decoded("/scene")
    require(len(msgs) == 1, f"/scene has {len(msgs)} messages, expected 1")
    upd = msgs[0][1]
    require(len(upd.entities) == 1, f"SceneUpdate has {len(upd.entities)} entities, expected 1")
    e = upd.entities[0]
    require(e.id == "box1", f"entity id {e.id!r}, expected 'box1'")
    require(e.frame_id == "base_link", f"entity frame_id {e.frame_id!r}, expected 'base_link'")
    require(len(e.cubes) == 1, f"entity has {len(e.cubes)} cubes, expected 1")
    c = e.cubes[0]
    pos, size, col = c.pose.position, c.size, c.color
    require((pos.x, pos.y, pos.z) == (1, 0, 0.5), f"cube position ({pos.x}, {pos.y}, {pos.z}), expected (1, 0, 0.5)")
    require((size.x, size.y, size.z) == (1, 2, 3), f"cube size ({size.x}, {size.y}, {size.z}), expected (1, 2, 3)")
    require((col.r, col.g, col.b, col.a) == (1, 0, 0, 1), f"cube color ({col.r}, {col.g}, {col.b}, {col.a}), expected red (1, 0, 0, 1)")

main(check)
