"""t18: server exposes service /add_two_ints: JSON {"a", "b"} -> JSON {"sum"}."""
from common import *

CASES = [(2, 40), (-7, 3), (123456, 654321)]

def check(sol, py):
    with Server(sol, py) as srv:
        async def body(c):
            caps = c.server_info.get("capabilities", [])
            require("services" in caps, f"server capabilities {caps} don't include services")
            out = []
            for k, (a, b) in enumerate(CASES, start=1):
                r = await c.call_service("/add_two_ints", json.dumps({"a": a, "b": b}).encode(), call_id=k)
                out.append(r)
            return out
        replies = connect(srv.port, body)
    for (a, b), r in zip(CASES, replies):
        require(r["encoding"] == "json", f"response encoding {r['encoding']!r}, expected 'json'")
        try:
            d = json.loads(r["payload"])
        except ValueError:
            raise Fail(f"response for a={a}, b={b} is not JSON: {r['payload'][:80]!r}")
        require(d.get("sum") == a + b, f"a={a}, b={b}: response {d}, expected sum {a+b}")

main(check)
