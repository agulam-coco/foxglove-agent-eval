"""Read what a solution produced the way a viewer would, without assuming topic or frame names.
Used by the realistic-tier checkers. Understands Foxglove schemas in protobuf or JSON."""
import asyncio
import base64
import json
import math
import struct
import time
from datetime import datetime

from google.protobuf import json_format

from common import Fail, parse_data, pb_decode

NUMERIC = {"UINT8": "B", "INT8": "b", "UINT16": "H", "INT16": "h", "UINT32": "I", "INT32": "i",
           "FLOAT32": "f", "FLOAT64": "d", 1: "B", 2: "b", 3: "H", 4: "h", 5: "I", 6: "i", 7: "f", 8: "d"}


def to_dict(msg_encoding, schema_name, schema_data, payload):
    """Decode one message to a dict with proto field names, or None if it can't be read."""
    try:
        if msg_encoding == "json":
            return json.loads(bytes(payload))
        if msg_encoding == "protobuf":
            return json_format.MessageToDict(pb_decode(schema_name, schema_data, payload),
                                             preserving_proto_field_name=True)
    except (ValueError, Fail):
        return None
    return None


def stamp(value, default):
    """A message's own timestamp in seconds (RFC 3339 string or {sec, nsec}), else default."""
    if isinstance(value, str):
        head, _, frac = value.rstrip("Z").partition(".")
        whole = datetime.fromisoformat(head + "+00:00").timestamp()
        return whole + (float("0." + frac) if frac else 0.0)
    if isinstance(value, dict) and value.get("sec"):
        return value["sec"] + value.get("nsec", 0) / 1e9
    return default


def vec(d):
    d = d or {}
    return (float(d.get("x", 0)), float(d.get("y", 0)), float(d.get("z", 0)))


def quat(d):
    d = d or {}
    q = (float(d.get("x", 0)), float(d.get("y", 0)), float(d.get("z", 0)), float(d.get("w", 0)))
    return q if any(q) else (0.0, 0.0, 0.0, 1.0)


def rotate(q, p):
    x, y, z, w = q
    n = math.sqrt(x * x + y * y + z * z + w * w)
    x, y, z, w = x / n, y / n, z / n, w / n
    tx, ty, tz = 2 * (y * p[2] - z * p[1]), 2 * (z * p[0] - x * p[2]), 2 * (x * p[1] - y * p[0])
    return (p[0] + w * tx + y * tz - z * ty, p[1] + w * ty + z * tx - x * tz, p[2] + w * tz + x * ty - y * tx)


def apply(pose, p):
    """pose = (translation, quaternion)"""
    r = rotate(pose[1], p)
    return (r[0] + pose[0][0], r[1] + pose[0][1], r[2] + pose[0][2])


def pose_of(d):
    d = d or {}
    return (vec(d.get("position")), quat(d.get("orientation")))


class Tree:
    """Transforms over time: child frame -> [(time, parent, translation, quaternion)]."""

    def __init__(self):
        self.edges = {}

    def add(self, schema, msg, t):
        if schema == "foxglove.FrameTransforms":
            items = msg.get("transforms", [])
        elif schema == "foxglove.FrameTransform":
            items = [msg]
        else:
            return
        for f in items:
            self.edges.setdefault(f.get("child_frame_id"), []).append(
                (stamp(f.get("timestamp"), t), f.get("parent_frame_id"), vec(f.get("translation")),
                 quat(f.get("rotation"))))

    def at(self, child, t):
        """(parent, pose) of child at time t: interpolated between samples, clamped at the ends."""
        samples = sorted(self.edges[child], key=lambda s: s[0])
        if t is None or t >= samples[-1][0]:
            s = samples[-1]
            return s[1], (s[2], s[3])
        if t <= samples[0][0]:
            s = samples[0]
            return s[1], (s[2], s[3])
        for a, b in zip(samples, samples[1:]):
            if a[0] <= t <= b[0]:
                k = 0 if b[0] == a[0] else (t - a[0]) / (b[0] - a[0])
                sign = 1 if sum(p * q for p, q in zip(a[3], b[3])) >= 0 else -1
                tr = tuple(p + k * (q - p) for p, q in zip(a[2], b[2]))
                ro = tuple(p + k * (sign * q - p) for p, q in zip(a[3], b[3]))
                return a[1], (tr, ro)

    def to_root(self, frame, p, t=None):
        seen = set()
        while frame in self.edges and frame not in seen:
            seen.add(frame)
            parent, pose = self.at(frame, t)
            p, frame = apply(pose, p), parent
        return p


def cloud_points(msg):
    """xyz of a foxglove.PointCloud, in its own frame (cloud pose applied)."""
    fields = {f.get("name"): (int(f.get("offset", 0)), NUMERIC[f.get("type")]) for f in msg.get("fields", [])}
    data = msg.get("data", "")
    data = base64.b64decode(data) if isinstance(data, str) else bytes(data)
    stride = int(msg.get("point_stride", 0))
    if not stride or "x" not in fields or "y" not in fields:
        return []
    pose = pose_of(msg.get("pose"))
    out = []
    for i in range(0, len(data) - stride + 1, stride):
        p = tuple(struct.unpack_from("<" + fields[n][1], data, i + fields[n][0])[0] if n in fields else 0.0
                  for n in ("x", "y", "z"))
        out.append(apply(pose, p))
    return out


def shapes(schema, msg):
    """Drawable geometry as (frame, kind, points). kind 'solid' has one centre point, 'outline' has vertices."""
    out = []
    if schema == "foxglove.SceneUpdate":
        for e in msg.get("entities", []):
            frame = e.get("frame_id")
            for key in ("cubes", "spheres", "cylinders", "arrows", "models"):
                for s in e.get(key, []):
                    out.append((frame, "solid", [pose_of(s.get("pose"))[0]]))
            for key in ("lines", "triangles"):
                for s in e.get(key, []):
                    pose = pose_of(s.get("pose"))
                    pts = [apply(pose, vec(p)) for p in s.get("points", [])]
                    if pts:
                        out.append((frame, "outline", pts))
    elif schema == "foxglove.PoseInFrame":
        out.append((msg.get("frame_id"), "solid", [pose_of(msg.get("pose"))[0]]))
    elif schema == "foxglove.PosesInFrame" and msg.get("poses"):
        out.append((msg.get("frame_id"), "solid", [pose_of(msg["poses"][-1])[0]]))
    elif schema == "foxglove.PointCloud":
        out.append((msg.get("frame_id"), "outline", cloud_points(msg)))
    return out


def watch(c, got):
    """Returns an async pump(seconds): subscribe to everything advertised and append
    (arrival_time, channel, decoded dict) to got."""
    subscribed = set()

    async def pump(seconds):
        end = time.time() + seconds
        while True:
            new = [i for i in c.channels if i not in subscribed]
            if new:
                subscribed.update(new)
                await c.ws.send(json.dumps({"op": "subscribe",
                                            "subscriptions": [{"id": i, "channelId": i} for i in new]}))
            left = end - time.time()
            if left <= 0:
                return
            try:
                m = await c._recv(min(left, 0.2))
            except asyncio.TimeoutError:
                continue
            d = parse_data(m)
            if not d or d[0] not in c.channels:
                continue
            ch = c.channels[d[0]]
            schema = ch.get("schema", "")
            raw = base64.b64decode(schema) if ch.get("schemaEncoding") == "protobuf" else b""
            msg = to_dict(ch["encoding"], ch.get("schemaName"), raw, d[2])
            if msg is not None:
                got.append((time.time(), ch, msg))

    return pump


def positions(got, tree):
    """Every position a viewer could be showing from these messages, in the root frame."""
    for _, ch, msg in got:
        tree.add(ch.get("schemaName"), msg, time.time())
    out = []
    for _, ch, msg in got:
        for frame, _, pts in shapes(ch.get("schemaName"), msg):
            out += [tree.to_root(frame, p) for p in pts]
    for child in tree.edges:
        out.append(tree.to_root(child, (0.0, 0.0, 0.0)))
    return out
