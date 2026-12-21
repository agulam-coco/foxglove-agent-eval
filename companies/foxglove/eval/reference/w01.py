import json, math
import foxglove
from foxglove import Channel, Schema
from foxglove.messages import Log, LogLevel, PoseInFrame, Pose, Vector3, Quaternion, Timestamp

T0 = 1_700_000_000 * 10**9
ts = lambda t: Timestamp(sec=t // 10**9, nsec=t % 10**9)
imu_schema = {"type": "object", "required": ["stamp_ns", "ax", "ay", "az"],
              "properties": {"stamp_ns": {"type": "integer"}, "ax": {"type": "number"},
                             "ay": {"type": "number"}, "az": {"type": "number"}}}
events = {0: (LogLevel.Info, "start"), 100: (LogLevel.Warning, "slip"), 200: (LogLevel.Info, "stop")}
with foxglove.open_mcap("out.mcap", allow_overwrite=True) as w:
    w.write_metadata("run_info", {"duration_s": "2.0", "robot": "rover-7"})
    imu = Channel("/imu", message_encoding="json",
                  schema=Schema(name="ImuSample", encoding="jsonschema", data=json.dumps(imu_schema).encode()))
    for tick in range(201):  # 10 ms ticks, 0..2.0 s
        t = T0 + tick * 10_000_000
        if tick in events:
            lvl, text = events[tick]
            foxglove.log("/log", Log(timestamp=ts(t), level=lvl, message=text, name="run"), log_time=t)
        if tick == 200:
            break
        imu.log({"stamp_ns": t, "ax": 0.1 * math.sin(2 * math.pi * tick * 0.01), "ay": 0.0, "az": 9.81}, log_time=t)
        if tick % 5 == 0:
            foxglove.log("/odom", PoseInFrame(timestamp=ts(t), frame_id="odom", pose=Pose(
                position=Vector3(x=0.5 * tick * 0.01, y=0, z=0), orientation=Quaternion(x=0, y=0, z=0, w=1))), log_time=t)
