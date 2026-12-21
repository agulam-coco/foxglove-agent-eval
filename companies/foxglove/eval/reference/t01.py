import foxglove
from foxglove.messages import Log, LogLevel, Timestamp

T0 = 1_700_000_000 * 10**9
with foxglove.open_mcap("out.mcap", allow_overwrite=True):
    for i in range(100):
        t = T0 + i * 100_000_000
        foxglove.log("/log", Log(timestamp=Timestamp(sec=t // 10**9, nsec=t % 10**9),
                                level=LogLevel.Info, message=f"tick {i}", name="eval"), log_time=t)
