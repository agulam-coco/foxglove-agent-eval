"""w02: robot driving +x at 1 m/s: /tf (world->base_link, base_link->lidar) and /scene (robot body + heading arrow
locked to base_link, goal sphere fixed in world), 10 steps at 10 Hz, one time per step everywhere."""
from common import *

T0 = 1_700_000_000 * 10**9

def check(sol, py):
    run_script(sol, py)
    m = Mcap("out.mcap")
    m.expect_typed("/tf", "foxglove.FrameTransforms")
    m.expect_typed("/scene", "foxglove.SceneUpdate")
    tf = sorted(m.decoded("/tf"), key=lambda x: x[0])
    sc = sorted(m.decoded("/scene"), key=lambda x: x[0])
    require(len(tf) == 10 and len(sc) == 10, f"/tf has {len(tf)} and /scene {len(sc)} messages, expected 10 each")
    for k in range(10):
        t = T0 + k * 100_000_000
        (lt1, f), (lt2, s) = tf[k], sc[k]
        require(lt1 == t and lt2 == t, f"step {k}: log times {lt1}/{lt2}, expected {t} on both topics")
        tfs = {(x.parent_frame_id, x.child_frame_id): x for x in f.transforms}
        require(set(tfs) == {("world", "base_link"), ("base_link", "lidar")}, f"step {k}: transforms {sorted(tfs)}")
        a, b = tfs[("world", "base_link")], tfs[("base_link", "lidar")]
        for x in (a, b):
            require(stamp_ns(x.timestamp) == t, f"step {k}: transform {x.parent_frame_id}->{x.child_frame_id} timestamp != step time")
            require(quat_equal(x.rotation, 0, 0, 0, 1), f"step {k}: {x.parent_frame_id}->{x.child_frame_id} rotation isn't identity")
        require(close(a.translation.x, 0.1 * k) and close(a.translation.y, 0) and close(a.translation.z, 0),
                f"step {k}: world->base_link x {a.translation.x}, expected {0.1*k}")
        require((round(b.translation.x, 9), round(b.translation.y, 9), round(b.translation.z, 9)) == (0.2, 0, 0.5),
                f"step {k}: base_link->lidar translation should be (0.2, 0, 0.5)")
        ents = {e.id: e for e in s.entities}
        require({"robot", "goal"} <= set(ents), f"step {k}: entities {sorted(ents)}, expected robot and goal")
        r, g = ents["robot"], ents["goal"]
        for e in (r, g):
            require(stamp_ns(e.timestamp) == t, f"step {k}: entity {e.id} timestamp != step time")
        require(r.frame_id == "base_link" and r.frame_locked, f"step {k}: robot must be in base_link with frame_locked=true (got {r.frame_id!r}, {r.frame_locked})")
        require(len(r.cubes) == 1 and len(r.arrows) == 1, f"step {k}: robot needs 1 cube and 1 arrow")
        c, ar = r.cubes[0], r.arrows[0]
        require((c.size.x, c.size.y, c.size.z) == (0.6, 0.4, 0.3), f"step {k}: robot cube size {(c.size.x, c.size.y, c.size.z)}")
        require(close(c.pose.position.x, 0) and close(c.pose.position.y, 0) and close(c.pose.position.z, 0), f"step {k}: robot cube should sit at the base_link origin")
        require((c.color.r, c.color.g, c.color.b, c.color.a) == (0, 0, 1, 1), f"step {k}: robot cube should be opaque blue")
        require(quat_equal(ar.pose.orientation, 0, 0, 0, 1) and close(ar.shaft_length, 0.5), f"step {k}: heading arrow should point +x (identity) with shaft_length 0.5")
        require(g.frame_id == "world", f"step {k}: goal frame {g.frame_id!r}, expected 'world'")
        require(len(g.spheres) == 1, f"step {k}: goal needs 1 sphere")
        sp = g.spheres[0]
        require((sp.pose.position.x, sp.pose.position.y, sp.pose.position.z) == (5, 0, 0), f"step {k}: goal sphere should be at (5, 0, 0) in world")
        require((sp.size.x, sp.size.y, sp.size.z) == (0.5, 0.5, 0.5), f"step {k}: goal sphere diameter should be 0.5")
        require((sp.color.r, sp.color.g, sp.color.b, sp.color.a) == (0, 1, 0, 1), f"step {k}: goal should be opaque green")

main(check)
