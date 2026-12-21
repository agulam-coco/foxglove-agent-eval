"""t04: metadata record run_info with exact keys, plus at least one /heartbeat message."""
from common import *

WANT = {"robot": "rover-7", "operator": "jason", "git_sha": "abc123"}

def check(sol, py):
    run_script(sol, py)
    m = Mcap("out.mcap")
    names = [n for n, _ in m.metadata]
    require("run_info" in names, f"no metadata record named 'run_info'; found {names or 'none'}")
    md = next(d for n, d in m.metadata if n == "run_info")
    require(md == WANT, f"run_info is {md}, expected {WANT}")
    require(m.count("/heartbeat") >= 1, "no messages on /heartbeat")

main(check)
