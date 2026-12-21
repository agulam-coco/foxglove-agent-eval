"""t16: live server named eval-bot publishing /status JSON {"ok": true, "seq": n} at ~10 Hz."""
from common import *

def check(sol, py):
    with Server(sol, py) as srv:
        async def body(c):
            name = c.server_info.get("name")
            require(name == "eval-bot", f"server name {name!r}, expected 'eval-bot'")
            ch = await c.channel_by_topic("/status")
            require(ch["encoding"] == "json", f"/status encoding {ch['encoding']!r}, expected 'json'")
            await c.subscribe(ch["id"], 1)
            t0 = time.time()
            msgs = await c.messages(1, 5, timeout=5)
            return msgs, time.time() - t0
        msgs, took = connect(srv.port, body)
    data = [json.loads(p) for _, p in msgs]
    require(all(d.get("ok") is True for d in data), f"messages don't all have ok: true: {data}")
    seqs = [d.get("seq") for d in data]
    require(all(isinstance(s, int) for s in seqs) and all(b == a + 1 for a, b in zip(seqs, seqs[1:])),
            f"seq values {seqs} aren't consecutive integers")
    require(took < 1.5, f"5 messages took {took:.2f}s; expected about 0.5s at 10 Hz")

main(check)
