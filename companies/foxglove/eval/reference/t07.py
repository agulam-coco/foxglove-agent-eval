import foxglove
from foxglove.channels import LocationFixChannel
from foxglove.messages import LocationFix

with foxglove.open_mcap("out.mcap", allow_overwrite=True):
    ch = LocationFixChannel("/gps", metadata={"sensor": "ublox-f9p", "rate_hz": "5"})
    for i in range(10):
        ch.log(LocationFix(frame_id="gps", latitude=41.7434 + i * 1e-5, longitude=-92.7238, altitude=300.0))
