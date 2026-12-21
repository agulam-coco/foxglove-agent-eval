"""w09: robot circling the origin: /tf (tangent heading), /points (36-point ring with intensity in base_link),
/path (PosesInFrame in world, growing); one time per step."""
from common import *

T0 = 1_700_000_000 * 10**9

def check(sol, py):
    run_script(sol, py)
    m = Mcap("out.mcap")
    m.expect_typed("/points", "foxglove.PointCloud")
    m.expect_typed("/path", "foxglove.PosesInFrame")
    tfch = m.channel("/tf")
    require(tfch["schema_name"] in ("foxglove.FrameTransform", "foxglove.FrameTransforms"), f"/tf schema {tfch['schema_name']!r}")
    tf = sorted(m.decoded("/tf"), key=lambda x: x[0])
    pc = sorted(m.decoded("/points"), key=lambda x: x[0])
    path = sorted(m.decoded("/path"), key=lambda x: x[0])
    require(len(tf) == len(pc) == len(path) == 30, f"expected 30 messages per topic; got /tf {len(tf)}, /points {len(pc)}, /path {len(path)}")
    for k in range(30):
        t = T0 + k * 100_000_000
        th = 0.5 * k * 0.1
        X, Y, yaw = 3 * math.cos(th), 3 * math.sin(th), th + math.pi / 2
        (l1, f), (l2, cl), (l3, pa) = tf[k], pc[k], path[k]
        require(l1 == l2 == l3 == t, f"step {k}: log times {l1}/{l2}/{l3}, expected all {t}")
        tfs = f.transforms if tfch["schema_name"].endswith("s") else [f]
        wb = [x for x in tfs if (x.parent_frame_id, x.child_frame_id) == ("world", "base_link")]
        require(len(wb) == 1, f"step {k}: need one world -> base_link transform")
        x = wb[0]
        require(stamp_ns(x.timestamp) == t, f"step {k}: transform timestamp != step time")
        require(close(x.translation.x, X, 1e-6) and close(x.translation.y, Y, 1e-6) and close(x.translation.z, 0, 1e-9),
                f"step {k}: base_link at ({x.translation.x:.3f}, {x.translation.y:.3f}), expected ({X:.3f}, {Y:.3f}) on the radius-3 circle")
        require(angle_diff(yaw_of(x.rotation), yaw) < 1e-6, f"step {k}: heading {yaw_of(x.rotation):.3f} rad, expected tangent {yaw % (2*math.pi):.3f}")
        require(cl.frame_id == "base_link" and stamp_ns(cl.timestamp) == t, f"step {k}: point cloud must be in base_link at the step time")
        fields = {fl.name: fl for fl in cl.fields}
        require({"x", "y", "z", "intensity"} <= set(fields), f"step {k}: point fields {sorted(fields)}, need x, y, z, intensity")
        ftype = cl.fields[0].DESCRIPTOR.fields_by_name["type"].enum_type
        require(all(ftype.values_by_number[fields[n].type].name == "FLOAT32" for n in ("x", "y", "z", "intensity")), f"step {k}: fields must be FLOAT32")
        st = cl.point_stride
        require(st >= 16 and len(cl.data) == 36 * st, f"step {k}: {len(cl.data)} bytes with stride {st}, expected 36 points")
        for j in range(36):
            v = {n: struct.unpack_from("<f", cl.data, j * st + fields[n].offset)[0] for n in ("x", "y", "z", "intensity")}
            a = 2 * math.pi * j / 36
            require(abs(v["x"] - math.cos(a)) < 1e-5 and abs(v["y"] - math.sin(a)) < 1e-5 and abs(v["z"] - 0.2) < 1e-6,
                    f"step {k} point {j}: ({v['x']:.3f}, {v['y']:.3f}, {v['z']:.3f}), expected ({math.cos(a):.3f}, {math.sin(a):.3f}, 0.2)")
            require(abs(v["intensity"] - j / 35) < 1e-6, f"step {k} point {j}: intensity {v['intensity']:.4f}, expected {j/35:.4f}")
        require(pa.frame_id == "world" and stamp_ns(pa.timestamp) == t, f"step {k}: /path must be in world at the step time")
        require(len(pa.poses) == k + 1, f"step {k}: path has {len(pa.poses)} poses, expected {k + 1} (every pose so far)")
        last = pa.poses[-1]
        require(close(last.position.x, X, 1e-6) and close(last.position.y, Y, 1e-6) and angle_diff(yaw_of(last.orientation), yaw) < 1e-6,
                f"step {k}: last path pose doesn't match the robot's current pose")

main(check)
