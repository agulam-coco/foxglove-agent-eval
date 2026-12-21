import foxglove

T0 = 1_700_000_000 * 10**9
with foxglove.open_mcap("out.mcap", allow_overwrite=True) as w:
    data = open("calibration.yaml", "rb").read()
    w.attach(log_time=T0, create_time=T0, name="calibration.yaml", media_type="application/yaml", data=data)
    foxglove.log("/heartbeat", {"ok": True})
