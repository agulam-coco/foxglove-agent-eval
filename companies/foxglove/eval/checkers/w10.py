"""w10: robot.log text -> /rosout Log messages (UTC times, mapped levels, name/message split), log_summary metadata,
and the original file attached."""
import re
from datetime import datetime, timezone
from common import *

LINE = re.compile(r"^(\S+Z) \[(\w+)\] ([^:]+): (.*)$")
LEVELS = {"DEBUG": "DEBUG", "INFO": "INFO", "WARN": "WARNING", "ERROR": "ERROR", "FATAL": "FATAL"}

def ns(iso):
    dt = datetime.strptime(iso, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)
    return int(dt.timestamp()) * 10**9 + dt.microsecond * 1000

def check(sol, py):
    raw = Path("robot.log").read_bytes()
    want = [(ns(m.group(1)), LEVELS[m.group(2)], m.group(3), m.group(4))
            for m in (LINE.match(l) for l in raw.decode().splitlines()) if m]
    run_script(sol, py, env={"TZ": "America/Chicago"})  # a local-time parse shows up as a 6 h offset
    m = Mcap("out.mcap")
    m.expect_typed("/rosout", "foxglove.Log")
    got = sorted(m.decoded("/rosout"), key=lambda x: x[0])
    require(len(got) == len(want), f"/rosout has {len(got)} messages, expected {len(want)} (one per valid line; skip lines that don't parse)")
    for i, ((lt, lg), (t, lvl, name, text)) in enumerate(zip(got, want)):
        level = lg.DESCRIPTOR.fields_by_name["level"].enum_type.values_by_number[lg.level].name
        require(lt == t and stamp_ns(lg.timestamp) == t,
                f"line {i}: log_time {lt} / timestamp {stamp_ns(lg.timestamp)}, expected {t} (the line's UTC time)")
        require(level == lvl, f"line {i}: level {level}, expected {lvl}")
        require(lg.name == name and lg.message == text, f"line {i}: name/message {lg.name!r}/{lg.message!r}, expected {name!r}/{text!r}")
    counts = {f"count_{l}": str(sum(1 for w in want if w[1] == l)) for l in ("DEBUG", "INFO", "WARNING", "ERROR")}
    md = dict(m.metadata).get("log_summary")
    require(md == counts, f"log_summary metadata is {md}, expected {counts}")
    att = [a for a in m.attachments if a.name == "robot.log"]
    require(len(att) == 1, f"expected one attachment named robot.log; found {[a.name for a in m.attachments]}")
    a = att[0]
    require(bytes(a.data) == raw and a.media_type == "text/plain", f"robot.log attachment: media type {a.media_type!r}, bytes match {bytes(a.data) == raw}")
    require(a.log_time == want[0][0] and a.create_time == want[0][0], "attachment log/create time should be the first line's time")

main(check)
