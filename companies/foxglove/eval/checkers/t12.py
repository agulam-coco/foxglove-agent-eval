"""t12: one PointCloud on /points: 100 float32 xyz points evenly on a radius-2 circle at z=0, frame lidar."""
from common import *

def check(sol, py):
    run_script(sol, py)
    m = Mcap("out.mcap")
    m.expect_typed("/points", "foxglove.PointCloud")
    msgs = m.decoded("/points")
    require(len(msgs) == 1, f"/points has {len(msgs)} messages, expected 1")
    pc = msgs[0][1]
    require(pc.frame_id == "lidar", f"frame_id {pc.frame_id!r}, expected 'lidar'")
    fields = {f.name: f for f in pc.fields}
    require({"x", "y", "z"} <= set(fields), f"fields are {sorted(fields)}, expected x, y, z")
    ftype = pc.fields[0].DESCRIPTOR.fields_by_name["type"].enum_type
    for n in "xyz":
        tname = ftype.values_by_number[fields[n].type].name
        require(tname == "FLOAT32", f"field {n} type {tname}, expected FLOAT32")
    stride = pc.point_stride
    require(stride >= 12, f"point_stride {stride} is too small for 3 float32 fields")
    require(len(pc.data) == 100 * stride, f"data is {len(pc.data)} bytes, expected 100 points x stride {stride}")
    angles = []
    for k in range(100):
        x, y, z = (struct.unpack_from("<f", pc.data, k * stride + fields[n].offset)[0] for n in "xyz")
        require(abs(math.hypot(x, y) - 2) < 1e-4 and abs(z) < 1e-6, f"point {k} ({x:.4f}, {y:.4f}, {z:.4f}) isn't on the radius-2 circle at z=0")
        angles.append(math.atan2(y, x) % (2 * math.pi))
    angles.sort()
    gaps = [b - a for a, b in zip(angles, angles[1:])] + [angles[0] + 2 * math.pi - angles[-1]]
    require(max(gaps) - min(gaps) < 1e-3, "points aren't evenly spaced around the circle")

main(check)
