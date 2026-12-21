"""t15: a background thread logs /imu at ~100 Hz for ~1 s; the file is finished properly (summary, stats, no gaps)."""
from common import *

def check(sol, py):
    t0 = time.time()
    run_script(sol, py, timeout=30)
    took = time.time() - t0
    m = Mcap("out.mcap")
    require(m.summary is not None and m.summary.statistics is not None,
            "out.mcap has no summary/statistics section, so the writer wasn't closed properly")
    msgs = m.decoded("/imu")
    n = len(msgs)
    require(60 <= n <= 140, f"/imu has {n} messages; 100 Hz for 1 s should give about 100")
    seqs = [d.get("seq") for _, d in msgs]
    require(sorted(seqs) == list(range(n)), "seq values aren't 0..N-1 with no gaps or repeats")
    require(m.summary.statistics.message_count == sum(m.count(t) for t in m.topics()),
            "summary statistics message count doesn't match the messages in the file")
    span = (max(lt for lt, _ in msgs) - min(lt for lt, _ in msgs)) / 1e9
    require(0.6 <= span <= 1.6, f"log times span {span:.2f}s, expected about 1s of real-time logging")
    require(took < 15, f"script took {took:.1f}s")

main(check)
