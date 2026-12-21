"""t08: convert trajectory.csv to PoseInFrame on /trajectory with log_time from the CSV and yaw -> quaternion."""
import csv
from common import *

def check(sol, py):
    rows = list(csv.DictReader(open("trajectory.csv")))
    run_script(sol, py)
    m = Mcap("out.mcap")
    m.expect_typed("/trajectory", "foxglove.PoseInFrame")
    msgs = sorted(m.decoded("/trajectory"), key=lambda x: x[0])
    require(len(msgs) == len(rows), f"/trajectory has {len(msgs)} messages, expected {len(rows)} (one per CSV row)")
    for i, (row, (lt, msg)) in enumerate(zip(rows, msgs)):
        want_t = round(float(row["time_s"]) * 1e9)
        require(abs(lt - want_t) <= 1000, f"row {i}: log_time {lt}, expected {want_t} (time_s in ns)")
        require(abs(stamp_ns(msg.timestamp) - want_t) <= 1000, f"row {i}: timestamp field doesn't match time_s")
        require(msg.frame_id == "odom", f"row {i}: frame_id {msg.frame_id!r}, expected 'odom'")
        p = msg.pose.position
        require(close(p.x, float(row["x"]), 1e-6) and close(p.y, float(row["y"]), 1e-6) and close(p.z, 0),
                f"row {i}: position ({p.x}, {p.y}, {p.z}) doesn't match CSV ({row['x']}, {row['y']}, 0)")
        yaw = float(row["yaw_rad"])
        require(quat_equal(msg.pose.orientation, 0, 0, math.sin(yaw / 2), math.cos(yaw / 2), 1e-6),
                f"row {i}: orientation isn't a rotation of yaw_rad={yaw} about z")

main(check)
