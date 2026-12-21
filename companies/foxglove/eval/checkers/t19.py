"""t19: server parameters max_speed=1.5, mode='auto', enabled=true; clients can read and change them."""
from common import *

def check(sol, py):
    with Server(sol, py) as srv:
        async def body(c):
            caps = c.server_info.get("capabilities", [])
            require("parameters" in caps, f"server capabilities {caps} don't include parameters")
            names = ["max_speed", "mode", "enabled"]
            r1 = await c.request({"op": "getParameters", "parameterNames": names, "id": "g1"}, "parameterValues")
            await c.ws.send(json.dumps({"op": "setParameters", "id": "s1",
                                        "parameters": [{"name": "max_speed", "value": 2.25}]}))
            await asyncio.sleep(0.5)
            r2 = await c.request({"op": "getParameters", "parameterNames": names, "id": "g2"}, "parameterValues")
            return r1, r2
        r1, r2 = connect(srv.port, body)
    v1 = {p["name"]: p.get("value") for p in r1.get("parameters", [])}
    require(close(v1.get("max_speed"), 1.5), f"max_speed read as {v1.get('max_speed')!r}, expected 1.5")
    require(v1.get("mode") == "auto", f"mode read as {v1.get('mode')!r}, expected 'auto'")
    require(v1.get("enabled") is True, f"enabled read as {v1.get('enabled')!r}, expected true")
    v2 = {p["name"]: p.get("value") for p in r2.get("parameters", [])}
    require(close(v2.get("max_speed"), 2.25), f"after setting max_speed=2.25 it reads back as {v2.get('max_speed')!r}")
    require(v2.get("mode") == "auto" and v2.get("enabled") is True, f"other parameters changed after the set: {v2}")

main(check)
