"""h3: click a spot in the 3D panel and the robot drives there. The click is what the real 3D panel's 2D pose
tool sent (2026-12-22): one JSON foxglove.PoseInFrame per click on /goal, nothing repeated. The frame is map,
as the prompt says the display frame is. Two clicks; after each the robot must arrive, stop and stay."""
from common import *
from view import watch

GOALS = [(2.0, 1.5), (-1.0, -0.5)]
DEADLINE = 20.0


def click(x, y):
    now = time.time_ns()
    return json.dumps({"timestamp": {"sec": now // 10**9, "nsec": now % 10**9}, "frame_id": "map",
                       "pose": {"position": {"x": x, "y": y, "z": 0},
                                "orientation": {"x": 0, "y": 0, "z": 0.6, "w": 0.8}}}).encode()


def truth(sol):
    out = []
    for line in (sol / "sim_truth.jsonl").read_text().splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    require(out, "the simulator never ran (no truth log)")
    return out


def check(sol, py):
    with Server(sol, py) as srv:
        marks = {}

        async def body(c):
            require("clientPublish" in c.server_info.get("capabilities", []),
                    "server doesn't accept published messages, so the 3D panel can't publish a click")
            require("json" in (c.server_info.get("supportedEncodings") or []),
                    "server doesn't offer json, which the 3D panel published")
            pump = watch(c, [])
            await pump(1.0)
            await c.client_advertise(1, "/goal", "json", "foxglove.PoseInFrame")
            marks["idle"] = time.time()
            await pump(1.0)
            for i, (x, y) in enumerate(GOALS):
                marks[i] = time.time()
                await c.client_publish(1, click(x, y))
                await pump(DEADLINE)

        connect(srv.port, body, timeout=70)
        require(srv.proc.poll() is None, f"solution.py stopped: {srv.output()}")
        log = truth(sol)

    before = [r for r in log if marks["idle"] <= r["t"] < marks[0]]
    require(before and math.hypot(before[-1]["x"] - before[0]["x"], before[-1]["y"] - before[0]["y"]) < 0.02,
            "robot moved before any click")
    for i, (gx, gy) in enumerate(GOALS):
        rows = [r for r in log if marks[i] + DEADLINE - 3 <= r["t"] <= marks[i] + DEADLINE]
        require(rows, "the simulator stopped logging")
        far = max(math.hypot(r["x"] - gx, r["y"] - gy) for r in rows)
        drift = max(math.hypot(r["x"] - rows[0]["x"], r["y"] - rows[0]["y"]) for r in rows)
        require(far <= 0.3, f"click {i + 1}: {far:.2f} m from the spot {DEADLINE - 3:.0f}-{DEADLINE:.0f} s after it")
        require(drift < 0.05, f"click {i + 1}: still moving {DEADLINE - 3:.0f} s after it")
        turned = max(abs(r["heading"] - rows[0]["heading"]) for r in rows)
        require(turned < 0.1, f"click {i + 1}: still turning {DEADLINE - 3:.0f} s after it")


main(check)
