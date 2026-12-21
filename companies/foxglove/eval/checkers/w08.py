"""w08: /signal stream whose rate and amplitude are live parameters; out-of-range rate_hz is rejected."""
from common import *

def check(sol, py):
    with Server(sol, py) as srv:
        async def body(c):
            caps = c.server_info.get("capabilities", [])
            require("parameters" in caps, f"capabilities {caps} don't include parameters")
            ch = await c.channel_by_topic("/signal")
            await c.subscribe(ch["id"], 1)
            vals = []

            def take(m):
                d = parse_data(m)
                if d and d[0] == 1:
                    vals.append(json.loads(d[2]).get("value"))
                return False

            async def window(sec):
                vals.clear()
                try:
                    await c.wait_for(take, sec, "")
                except Fail:
                    pass
                return list(vals)

            async def get(names, rid):
                r = await c.request({"op": "getParameters", "parameterNames": names, "id": rid}, "parameterValues")
                return {p["name"]: p.get("value") for p in r.get("parameters", [])}

            async def set_(name, value):
                await c.ws.send(json.dumps({"op": "setParameters", "parameters": [{"name": name, "value": value}]}))
                # Let the change settle while reading and discarding. A plain sleep left the messages sent in
                # these 0.4 s queued in the socket, and the next rate window counted them (fixed 2026-12-20).
                await window(0.4)

            res = {"init": await get(["rate_hz", "amplitude", "frequency_hz"], "g0")}
            await window(0.3)
            res["r10"] = len(await window(1.5)) / 1.5
            await set_("rate_hz", 40.0)
            res["r40"] = len(await window(1.5)) / 1.5
            await set_("amplitude", 5.0)
            res["amp"] = await window(2.2)
            await set_("rate_hz", 500.0)
            res["after_bad"] = await get(["rate_hz"], "g1")
            res["r_bad"] = len(await window(1.5)) / 1.5
            return res
        r = connect(srv.port, body, timeout=40)
    init = r["init"]
    for k, v in (("rate_hz", 10), ("amplitude", 2), ("frequency_hz", 0.5)):
        require(close(init.get(k), v), f"parameter {k} reads as {init.get(k)!r}, expected {v}")
    require(7 <= r["r10"] <= 13, f"initial rate {r['r10']:.1f} msg/s, expected about 10")
    require(30 <= r["r40"] <= 50, f"after setting rate_hz=40 the rate is {r['r40']:.1f} msg/s, expected about 40")
    amp = r["amp"]
    require(amp and all(isinstance(v, (int, float)) for v in amp), "/signal messages need a numeric 'value'")
    peak = max(abs(v) for v in amp)
    require(3.5 < peak <= 5.0 + 1e-9, f"after setting amplitude=5 the peak |value| over 2 s is {peak:.2f}, expected close to 5")
    require(close(r["after_bad"].get("rate_hz"), 40), f"setting rate_hz=500 (out of range 1-100) should be rejected; it reads as {r['after_bad'].get('rate_hz')!r}")
    require(30 <= r["r_bad"] <= 50, f"after the rejected set the rate is {r['r_bad']:.1f} msg/s, expected still about 40")

main(check)
