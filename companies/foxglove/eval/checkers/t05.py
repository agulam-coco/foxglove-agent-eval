"""t05: calibration.yaml stored as an MCAP attachment with exact bytes, media type, and times."""
from common import *

T0 = 1_700_000_000 * 10**9

def check(sol, py):
    expected = Path("calibration.yaml").read_bytes()
    run_script(sol, py)
    m = Mcap("out.mcap")
    names = [a.name for a in m.attachments]
    require(names.count("calibration.yaml") == 1, f"expected one attachment named calibration.yaml; found {names or 'none'}")
    a = next(a for a in m.attachments if a.name == "calibration.yaml")
    require(a.media_type == "application/yaml", f"media type {a.media_type!r}, expected 'application/yaml'")
    require(bytes(a.data) == expected, "attachment bytes differ from calibration.yaml")
    require(a.log_time == T0 and a.create_time == T0, f"log_time/create_time {a.log_time}/{a.create_time}, expected {T0}")
    require(m.count("/heartbeat") >= 1, "no messages on /heartbeat")

main(check)
