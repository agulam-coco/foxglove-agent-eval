import foxglove

with foxglove.open_mcap("out.mcap", allow_overwrite=True) as w:
    w.write_metadata("run_info", {"robot": "rover-7", "operator": "jason", "git_sha": "abc123"})
    foxglove.log("/heartbeat", {"ok": True})
