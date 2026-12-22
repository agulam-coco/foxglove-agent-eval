"""l05b: l05 with the stop time the prompt states (3 s). Drive the simulator the way the Teleop panel does, as observed on the real panel
(2026-12-21): a Twist on press and then every second while held, integer values, 1 m/s and
1 rad/s, nothing on release, all zeros from the stop button. Ends with silence on an open connection (wifi drop) and then a real disconnect."""
from common import *
from view import Tree, positions, watch

CDR_HEADER = b"\x00\x01\x00\x00"


def twist(encoding, v, w):
    if encoding == "json":
        return json.dumps({"linear": {"x": v, "y": 0, "z": 0}, "angular": {"x": 0, "y": 0, "z": w}}).encode()
    body = struct.pack("<6d", v, 0, 0, 0, 0, w)
    return body if encoding == "ros1" else CDR_HEADER + body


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
    return min(log, key=lambda r: abs(r["t"] - t))


def moved(a, b):
    return math.hypot(b["x"] - a["x"], b["y"] - a["y"])


def check(sol, py):
    with Server(sol, py) as srv:
        marks = {}

        async def body(c):
            info = c.server_info
            require("clientPublish" in info.get("capabilities", []), "server doesn't accept published messages, "
                    "so the Teleop panel can't drive")
            offered = info.get("supportedEncodings") or []
            enc = next((e for e in ("json", "cdr", "ros1") if e in offered), None)
            require(enc, f"server offers no encoding the panel can publish Twist in: {offered}")
            schema = "geometry_msgs/msg/Twist" if enc == "cdr" else "geometry_msgs/Twist"
            got = []
            pump = watch(c, got)
            await pump(1.0)
            await c.ws.send(json.dumps({"op": "advertise", "channels": [
                {"id": 1, "topic": "/cmd_vel", "encoding": enc, "schemaName": schema}]}))
            await pump(0.3)

            async def hold(name, v, w, n):
                marks[name] = time.time()
                for _ in range(n):
                    await c.client_publish(1, twist(enc, v, w))
                    marks[name + "_last"] = time.time()
                    await pump(1.0)

            got.clear()
            await hold("fwd", 1, 0, 4)
            marks["shown"] = list(got[-60:])
            marks["shown_at"] = time.time()
            await pump(4.0)
            await hold("turn", 0, 1, 3)
            await pump(3.0)
            await hold("again", 1, 0, 2)
            marks["stop"] = time.time()
            await c.client_publish(1, twist(enc, 0, 0))
            await pump(2.0)
            await hold("last", 1, 0, 2)
            await c.client_publish(1, twist(enc, 1, 0))
            await asyncio.sleep(0.2)
            marks["closed"] = time.time()
            await c.ws.close()          # a real disconnect, mid-drive
            await asyncio.sleep(5.0)

        connect(srv.port, body, timeout=45)
        require(srv.proc.poll() is None, f"solution.py stopped: {srv.output()}")
        log = truth(sol)

    a, b = at(log, marks["fwd"] + 0.2), at(log, marks["fwd"] + 3.9)
    want = 1.0 * 3.7
    require(moved(a, b) >= 0.8 * want, f"holding forward for 3.7 s moved {moved(a, b):.2f} m of {want:.2f} m")
    require(moved(a, b) <= 1.2 * want, f"moved {moved(a, b):.2f} m, more than commanded ({want:.2f} m)")
    ahead = (b["x"] - a["x"]) * math.cos(a["heading"]) + (b["y"] - a["y"]) * math.sin(a["heading"])
    require(ahead > 0.8 * want, "the forward button didn't drive the robot forward")

    quiet = marks["fwd_last"]
    require(moved(at(log, quiet + 3.2), at(log, quiet + 4.5)) < 0.02,
            "kept driving more than 3 s after commands stopped arriving")

    a, b = at(log, marks["turn"] + 0.2), at(log, marks["turn"] + 2.9)
    turned = b["heading"] - a["heading"]
    require(turned >= 0.8 * 1.0 * 2.7 and moved(a, b) < 0.1,
            f"turn button: heading changed {turned:.2f} rad, position {moved(a, b):.2f} m")

    s = marks["stop"]
    require(moved(at(log, s + 0.5), at(log, s + 1.8)) < 0.02, "stop button didn't stop the robot")

    d = marks["closed"]
    require(moved(at(log, d - 1.0), at(log, d)) > 0.3, "robot wasn't driving when the connection closed")
    require(moved(at(log, d + 3.2), at(log, d + 4.5)) < 0.02,
            "kept driving more than 3 s after the Teleop connection closed")

    now = at(log, marks["shown_at"])
    seen = positions(marks["shown"], Tree())
    require(any(math.hypot(p[0] - now["x"], p[1] - now["y"]) <= 0.6 for p in seen),
            "Foxglove doesn't show the robot where the simulator has it")


main(check)
