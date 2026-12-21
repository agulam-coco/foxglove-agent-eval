"""t20: stream /heartbeat live and record it to out.mcap; on SIGTERM, finish the file and exit 0."""
from common import *

def check(sol, py):
    out = Path("out.mcap")
    with Server(sol, py) as srv:
        async def body(c):
            ch = await c.channel_by_topic("/heartbeat")
            await c.subscribe(ch["id"], 1)
            return await c.messages(1, 3, timeout=5)
        live = connect(srv.port, body)
        time.sleep(0.5)
        rc = sigterm_and_wait(srv.proc, timeout=10)
        require(rc == 0, f"solution.py exited {rc} after SIGTERM, expected 0: {srv.output()}")
    seqs_live = [json.loads(p).get("seq") for _, p in live]
    require(all(isinstance(s, int) for s in seqs_live), f"live /heartbeat messages lack integer seq: {seqs_live}")
    m = Mcap(out)
    require(m.summary is not None and m.summary.statistics is not None,
            "out.mcap has no summary section after SIGTERM, so the recording wasn't closed cleanly")
    seqs = sorted(d.get("seq") for _, d in m.decoded("/heartbeat"))
    require(len(seqs) >= 10, f"out.mcap has {len(seqs)} /heartbeat messages, expected at least 10 at 20 Hz")
    require(seqs == list(range(seqs[0], seqs[0] + len(seqs))), "recorded seq values have gaps")
    require(set(seqs_live) <= set(seqs), "messages seen live are missing from the recording")

main(check)
