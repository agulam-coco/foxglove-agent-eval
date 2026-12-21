import re
from datetime import datetime, timezone
import foxglove
from foxglove.messages import Log, LogLevel, Timestamp

LINE = re.compile(r"^(\S+Z) \[(\w+)\] ([^:]+): (.*)$")
LEVELS = {"DEBUG": LogLevel.Debug, "INFO": LogLevel.Info, "WARN": LogLevel.Warning, "WARNING": LogLevel.Warning,
          "ERROR": LogLevel.Error, "FATAL": LogLevel.Fatal}
NAMES = {"DEBUG": "DEBUG", "INFO": "INFO", "WARN": "WARNING", "WARNING": "WARNING", "ERROR": "ERROR", "FATAL": "FATAL"}

def to_ns(iso):
    dt = datetime.strptime(iso, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)
    return int(dt.timestamp()) * 10**9 + dt.microsecond * 1000

raw = open("robot.log", "rb").read()
entries = []
for line in raw.decode().splitlines():
    m = LINE.match(line)
    if m and m.group(2) in LEVELS:
        entries.append((to_ns(m.group(1)), m.group(2), m.group(3), m.group(4)))
counts = {f"count_{l}": 0 for l in ("DEBUG", "INFO", "WARNING", "ERROR")}
with foxglove.open_mcap("out.mcap", allow_overwrite=True) as w:
    for t, lvl, name, text in entries:
        foxglove.log("/rosout", Log(timestamp=Timestamp(sec=t // 10**9, nsec=t % 10**9), level=LEVELS[lvl], name=name, message=text), log_time=t)
        key = f"count_{NAMES[lvl]}"
        if key in counts:
            counts[key] += 1
    w.write_metadata("log_summary", {k: str(v) for k, v in counts.items()})
    w.attach(log_time=entries[0][0], create_time=entries[0][0], name="robot.log", media_type="text/plain", data=raw)
