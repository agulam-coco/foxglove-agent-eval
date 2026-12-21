"""t14: server accepts client-published JSON on /cmd_vel and appends each message to received.jsonl."""
from common import *

SENT = [{"linear": 0.5 * k, "angular": -0.1 * k} for k in range(3)]

def check(sol, py):
    out = Path("received.jsonl")
    if out.exists():
        out.unlink()
    with Server(sol, py) as srv:
        async def body(c):
            caps = c.server_info.get("capabilities", [])
            require("clientPublish" in caps, f"server capabilities {caps} don't include clientPublish")
            await c.client_advertise(7, "/cmd_vel")
            await c.client_advertise(8, "/other")
            await asyncio.sleep(0.3)
            for msg in SENT:
                await c.client_publish(7, json.dumps(msg).encode())
            await c.client_publish(8, json.dumps({"ignore": True}).encode())
            await asyncio.sleep(1.5)
        connect(srv.port, body)
        require(srv.proc.poll() is None, f"server exited while handling client messages: {srv.output()}")
    require(out.exists(), "received.jsonl was not created")
    lines = [l for l in out.read_text().splitlines() if l.strip()]
    got = [json.loads(l) for l in lines]
    require(got == SENT, f"received.jsonl has {got}, expected exactly the 3 /cmd_vel messages {SENT}")

main(check)
