"""w06: live /counter stream plus /recording/start and /recording/stop services that open and finish rec.mcap."""
from common import *

def call_json(c, name, k):
    async def go():
        r = await c.call_service(name, b"{}", call_id=k)
        try:
            return json.loads(r["payload"])
        except ValueError:
            raise Fail(f"{name} response isn't JSON: {r['payload'][:80]!r}")
    return go()

def check(sol, py):
    out = Path("rec.mcap")
    if out.exists():
        out.unlink()
    with Server(sol, py) as srv:
        async def body(c):
            caps = c.server_info.get("capabilities", [])
            require("services" in caps, f"capabilities {caps} don't include services")
            r1 = await call_json(c, "/recording/start", 1)
            require(r1.get("ok") is True and r1.get("path") == "rec.mcap", f"/recording/start returned {r1}, expected {{'ok': true, 'path': 'rec.mcap'}}")
            await asyncio.sleep(1.0)
            r2 = await call_json(c, "/recording/start", 2)
            require(r2.get("ok") is False, f"calling /recording/start while recording returned {r2}, expected ok: false")
            await asyncio.sleep(0.5)
            r3 = await call_json(c, "/recording/stop", 3)
            require(r3.get("ok") is True and isinstance(r3.get("messages"), int), f"/recording/stop returned {r3}, expected ok: true and an int messages count")
            ch = await c.channel_by_topic("/counter")
            await c.subscribe(ch["id"], 1)
            after = await c.messages(1, 3, timeout=3)
            return r3, after
        r3, after = connect(srv.port, body)
        require(srv.proc.poll() is None, "server exited after stop; it should keep running")
        m = Mcap(out)
        require(m.summary is not None and m.summary.statistics is not None, "rec.mcap has no summary after stop; the recording wasn't finished")
        ns = sorted(d.get("n") for _, d in m.decoded("/counter"))
        require(20 <= len(ns) <= 40, f"rec.mcap has {len(ns)} /counter messages; ~1.5 s at 20 Hz should be about 30")
        require(ns == list(range(ns[0], ns[0] + len(ns))), "recorded n values have gaps")
        require(r3["messages"] == len(ns), f"/recording/stop reported {r3['messages']} messages but rec.mcap has {len(ns)}")
        live_ns = [json.loads(p).get("n") for _, p in after]
        require(all(n > ns[-1] for n in live_ns), "after stop, the live stream should keep counting up")

main(check)
