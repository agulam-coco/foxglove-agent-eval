"""t07: /gps LocationFix messages with channel metadata."""
from common import *

def check(sol, py):
    run_script(sol, py)
    m = Mcap("out.mcap")
    ch = m.expect_typed("/gps", "foxglove.LocationFix")
    want_md = {"sensor": "ublox-f9p", "rate_hz": "5"}
    require(all(ch["metadata"].get(k) == v for k, v in want_md.items()),
            f"/gps channel metadata is {ch['metadata']}, expected to include {want_md}")
    msgs = m.decoded("/gps")
    require(len(msgs) == 10, f"/gps has {len(msgs)} messages, expected 10")
    msgs.sort(key=lambda x: x[0])
    for i, (_, f) in enumerate(msgs):
        require(f.frame_id == "gps", f"fix {i}: frame_id {f.frame_id!r}, expected 'gps'")
        require(close(f.latitude, 41.7434 + i * 1e-5, 1e-9), f"fix {i}: latitude {f.latitude}, expected {41.7434 + i*1e-5}")
        require(close(f.longitude, -92.7238, 1e-9), f"fix {i}: longitude {f.longitude}, expected -92.7238")
        require(close(f.altitude, 300.0, 1e-9), f"fix {i}: altitude {f.altitude}, expected 300")

main(check)
