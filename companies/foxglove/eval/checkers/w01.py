"""w01: simulated 2 s run: /imu (JSON schema ImuSample, 100 Hz), /odom (PoseInFrame, 20 Hz), /log (Log events),
one simulated clock, message times == log times, written in time order, plus run_info metadata."""
from common import *

T0 = 1_700_000_000 * 10**9

def check(sol, py):
    run_script(sol, py)
    m = Mcap("out.mcap")
    # /imu
    ch = m.channel("/imu")
    require(ch["message_encoding"] == "json" and ch["schema_encoding"] == "jsonschema" and ch["schema_name"] == "ImuSample",
            f"/imu should be JSON with a JSON Schema named ImuSample; got {ch['message_encoding']}/{ch['schema_encoding']}/{ch['schema_name']}")
    schema = json.loads(bytes(ch["schema_data"]))
    for k in ("stamp_ns", "ax", "ay", "az"):
        require(k in schema.get("properties", {}) and k in schema.get("required", []), f"ImuSample schema must declare and require {k!r}")
    imu = sorted(m.decoded("/imu"), key=lambda x: x[0])
    require(len(imu) == 200, f"/imu has {len(imu)} messages, expected 200 (100 Hz for 2 s)")
    for k, (lt, d) in enumerate(imu):
        t = T0 + k * 10_000_000
        require(lt == t, f"/imu message {k}: log_time {lt}, expected {t} (simulated clock)")
        require(d.get("stamp_ns") == t, f"/imu message {k}: stamp_ns {d.get('stamp_ns')} != log time {t}")
        require(close(d.get("ax"), 0.1 * math.sin(2 * math.pi * k * 0.01), 1e-9) and close(d.get("ay"), 0) and close(d.get("az"), 9.81),
                f"/imu message {k}: values {d} don't match ax=0.1*sin(2*pi*t), ay=0, az=9.81")
    # /odom
    m.expect_typed("/odom", "foxglove.PoseInFrame")
    odom = sorted(m.decoded("/odom"), key=lambda x: x[0])
    require(len(odom) == 40, f"/odom has {len(odom)} messages, expected 40 (20 Hz for 2 s)")
    for k, (lt, p) in enumerate(odom):
        t = T0 + k * 50_000_000
        require(lt == t and stamp_ns(p.timestamp) == t, f"/odom message {k}: log_time {lt} / timestamp {stamp_ns(p.timestamp)}, expected both {t}")
        require(p.frame_id == "odom", f"/odom message {k}: frame_id {p.frame_id!r}, expected 'odom'")
        require(close(p.pose.position.x, 0.5 * k * 0.05, 1e-9), f"/odom message {k}: x {p.pose.position.x}, expected {0.5*k*0.05}")
        require(quat_equal(p.pose.orientation, 0, 0, 0, 1), f"/odom message {k}: rotation isn't identity")
    # /log
    m.expect_typed("/log", "foxglove.Log")
    logs = sorted(m.decoded("/log"), key=lambda x: x[0])
    want = [(0, "INFO", "start"), (1_000_000_000, "WARNING", "slip"), (2_000_000_000, "INFO", "stop")]
    require(len(logs) == 3, f"/log has {len(logs)} messages, expected 3")
    for (lt, lg), (dt, lvl, text) in zip(logs, want):
        level = lg.DESCRIPTOR.fields_by_name["level"].enum_type.values_by_number[lg.level].name
        require(lt == T0 + dt and stamp_ns(lg.timestamp) == T0 + dt, f"/log {text!r}: log_time/timestamp should both be {T0 + dt}, got {lt}/{stamp_ns(lg.timestamp)}")
        require(level == lvl and lg.message == text, f"/log at {dt/1e9}s: got {level} {lg.message!r}, expected {lvl} {text!r}")
    # cross-topic order and metadata
    times = [lt for _, lt in m.order]
    require(all(b >= a for a, b in zip(times, times[1:])), "messages aren't written in time order across topics")
    md = dict(m.metadata).get("run_info")
    require(md == {"duration_s": "2.0", "robot": "rover-7"}, f"run_info metadata is {md}, expected {{'duration_s': '2.0', 'robot': 'rover-7'}}")

main(check)
