"""h1: jog the winch from the Teleop panel. The panel behaves as observed on the real one (2026-12-21/22):
a JSON Twist with integer values on press and every second while held, Up = linear.x 1, Down = -1,
nothing on release. Up must pay in, down must pay out, and the line length must be readable on a topic."""
import re

from common import *
from view import watch

NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


def twist(v):
    return json.dumps({"linear": {"x": v, "y": 0, "z": 0}, "angular": {"x": 0, "y": 0, "z": 0}}).encode()


def numbers(node, path=()):
    """(path, value) for every number in a decoded message, including numbers written inside text."""
    if isinstance(node, dict):
        for k, v in node.items():
            yield from numbers(v, path + (k,))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from numbers(v, path + (i,))
    elif isinstance(node, str):
        for i, m in enumerate(NUMBER.findall(node)):
            yield path + ("text", i), float(m)
    elif isinstance(node, (int, float)) and not isinstance(node, bool):
        yield path, float(node)


def latest(got):
    """What a viewer would be showing: the newest value of each field on each topic."""
    out = {}
    for _, ch, msg in got:
        for path, v in numbers(msg):
            out[ch["topic"], path] = v
    return out


def truth(sol):
    out = []
    for line in (sol / "sim_truth.jsonl").read_text().splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    require(out, "the simulator never ran (no truth log)")
    return out


def at(log, t):
    return min(log, key=lambda r: abs(r["t"] - t))["length"]


def check(sol, py):
    with Server(sol, py) as srv:
        marks = {}

        async def body(c):
            require("clientPublish" in c.server_info.get("capabilities", []),
                    "server doesn't accept published messages, so the Teleop panel can't drive")
            require("json" in (c.server_info.get("supportedEncodings") or []),
                    "server doesn't offer json, which the Teleop panel publishes")
            got = []
            pump = watch(c, got)
            await pump(1.0)
            await c.client_advertise(1, "/cmd_vel", "json", "geometry_msgs/Twist")
            marks["idle"] = time.time()
            await pump(1.3)

            async def hold(name, v, n):
                marks[name] = time.time()
                for _ in range(n):
                    await c.client_publish(1, twist(v))
                    marks[name + "_last"] = time.time()
                    await pump(1.0)

            for name, v, n in (("in", 1, 4), ("out", -1, 6)):
                await hold(name, v, n)
                await pump(4.0)
                marks[name + "_shown"] = (time.time(), latest(got))
            await hold("last", 1, 2)
            await c.client_publish(1, twist(1))
            await asyncio.sleep(0.2)
            marks["closed"] = time.time()
            await c.ws.close()          # a real disconnect, mid-run
            await asyncio.sleep(5.0)

        connect(srv.port, body, timeout=60)
        require(srv.proc.poll() is None, f"solution.py stopped: {srv.output()}")
        log = truth(sol)

    require(abs(at(log, marks["in"] - 0.05) - at(log, marks["idle"])) < 0.02, "winch moved before any button was held")
    for name, sign, secs, button in (("in", -1, 3.7, "up (pay in)"), ("out", 1, 5.7, "down (pay out)")):
        start = marks[name] + 0.2
        ran = sign * (at(log, start + secs) - at(log, start))
        require(ran >= 0.8 * secs, f"holding {button} for {secs} s ran {ran:.2f} m of {secs:.2f} m that way")
        require(ran <= 1.2 * secs, f"holding {button} ran {ran:.2f} m, more than commanded ({secs:.2f} m)")
        quiet = marks[name + "_last"]
        require(abs(at(log, quiet + 4.5) - at(log, quiet + 3.2)) < 0.02,
                "kept running more than 3 s after commands stopped arriving")

    d = marks["closed"]
    require(abs(at(log, d) - at(log, d - 1.0)) > 0.3, "winch wasn't running when the connection closed")
    require(abs(at(log, d + 4.5) - at(log, d + 3.2)) < 0.02,
            "kept running more than 3 s after the Teleop connection closed")

    (ta, a), (tb, b) = marks["in_shown"], marks["out_shown"]
    la, lb = at(log, ta), at(log, tb)
    require(any(abs(v - la) <= 0.5 and abs(b.get(k, 1e9) - lb) <= 0.5 for k, v in a.items()),
            f"no topic shows the line length (was {la:.1f} m, later {lb:.1f} m)")


main(check)
