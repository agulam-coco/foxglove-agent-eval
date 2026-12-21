"""Shared helpers for Foxglove task checkers.

A checker is run as:  <grader python> tN.py --solution-dir DIR --python RUNNER_PY
It runs solution.py itself (with RUNNER_PY, a clean venv with only the pinned SDK), inspects the
output, and prints {"pass": bool, "reason": str} as its last line.

Checks use only public tools: the mcap reader, protobuf, and a plain WebSocket client speaking the
SDK's foxglove.sdk.v1 subprotocol on 127.0.0.1. Nothing here touches the network beyond localhost.
"""
import argparse
import asyncio
import json
import math
import os
import signal
import socket
import struct
import subprocess
import sys
import time
from base64 import b64decode
from pathlib import Path

from google.protobuf import descriptor_pb2, descriptor_pool, message_factory
from mcap.reader import make_reader

SUBPROTOCOL = "foxglove.sdk.v1"


class Fail(Exception):
    pass


def require(cond, msg):
    if not cond:
        raise Fail(msg)


def close(a, b, tol=1e-6):
    return a is not None and b is not None and abs(a - b) <= tol


def main(check):
    ap = argparse.ArgumentParser()
    ap.add_argument("--solution-dir", required=True)
    ap.add_argument("--python", required=True)
    a = ap.parse_args()
    sol = Path(a.solution_dir)
    os.chdir(sol)
    try:
        check(sol, a.python)
        out = {"pass": True, "reason": "ok"}
    except Fail as e:
        out = {"pass": False, "reason": str(e)}
    except Exception as e:  # malformed output usually lands here; still the solution's failure
        out = {"pass": False, "reason": f"{type(e).__name__}: {e}"[:400]}
    print(json.dumps(out))


# ---------------------------------------------------------------- running the solution

def _tail(text, n=300):
    text = (text or "").strip()
    return text[-n:] if text else "(no output)"


def run_script(sol, py, timeout=60, env=None):
    try:
        r = subprocess.run([py, "solution.py"], cwd=sol, capture_output=True, text=True, timeout=timeout,
                           env=dict(os.environ, **(env or {})))
    except subprocess.TimeoutExpired:
        raise Fail(f"solution.py did not exit within {timeout}s")
    require(r.returncode == 0, f"solution.py exited {r.returncode}: {_tail(r.stderr)}")
    return r


# ---------------------------------------------------------------- MCAP

_pb_cache = {}


def pb_class(schema_name, schema_data):
    key = (schema_name, bytes(schema_data))
    if key not in _pb_cache:
        fds = descriptor_pb2.FileDescriptorSet.FromString(bytes(schema_data))
        pool = descriptor_pool.DescriptorPool()
        pending = list(fds.file)
        while pending:  # add files once their dependencies are in
            progressed = False
            for fd in list(pending):
                try:
                    pool.Add(fd)
                    pending.remove(fd)
                    progressed = True
                except (TypeError, KeyError):
                    continue
            if not progressed:
                raise Fail(f"could not load protobuf schema {schema_name}")
        _pb_cache[key] = message_factory.GetMessageClass(pool.FindMessageTypeByName(schema_name))
    return _pb_cache[key]


def pb_decode(schema_name, schema_data, payload):
    return pb_class(schema_name, schema_data).FromString(bytes(payload))


class Mcap:
    """Everything a checker wants from one file, read once."""

    def __init__(self, path):
        path = Path(path)
        require(path.exists(), f"{path.name} was not created")
        require(path.stat().st_size > 0, f"{path.name} is empty")
        with open(path, "rb") as f:
            reader = make_reader(f)
            try:
                self.summary = reader.get_summary()
            except Exception as e:
                raise Fail(f"{path.name}: could not read summary ({type(e).__name__}: {e})")
            self.channels = {}  # topic -> dict
            self.messages = {}  # topic -> list of (log_time, publish_time, data)
            self.order = []     # (topic, log_time) for every message, in file order
            try:
                for schema, channel, message in reader.iter_messages(log_time_order=False):
                    if channel.topic not in self.channels:
                        self.channels[channel.topic] = {
                            "message_encoding": channel.message_encoding,
                            "schema_name": schema.name if schema else None,
                            "schema_encoding": schema.encoding if schema else None,
                            "schema_data": schema.data if schema else b"",
                            "metadata": dict(channel.metadata or {}),
                        }
                        self.messages[channel.topic] = []
                    self.messages[channel.topic].append((message.log_time, message.publish_time, message.data))
                    self.order.append((channel.topic, message.log_time))
            except Fail:
                raise
            except Exception as e:
                raise Fail(f"{path.name} is not a valid MCAP file ({type(e).__name__}: {e})")
            # channels with zero messages still count as present if they're in the summary
            if self.summary:
                for ch in self.summary.channels.values():
                    if ch.topic not in self.channels:
                        sc = self.summary.schemas.get(ch.schema_id)
                        self.channels[ch.topic] = {
                            "message_encoding": ch.message_encoding,
                            "schema_name": sc.name if sc else None,
                            "schema_encoding": sc.encoding if sc else None,
                            "schema_data": sc.data if sc else b"",
                            "metadata": dict(ch.metadata or {}),
                        }
                        self.messages[ch.topic] = []
            f.seek(0)
            reader = make_reader(f)
            self.metadata = [(m.name, dict(m.metadata)) for m in reader.iter_metadata()]
            f.seek(0)
            reader = make_reader(f)
            self.attachments = [a for a in reader.iter_attachments()]

    def topics(self):
        return set(self.channels)

    def channel(self, topic):
        require(topic in self.channels,
                f"no channel {topic!r}; topics found: {sorted(self.channels) or 'none'}")
        return self.channels[topic]

    def count(self, topic):
        return len(self.messages.get(topic, []))

    def decoded(self, topic):
        """List of (log_time, decoded message). JSON -> dict, protobuf -> message object."""
        ch = self.channel(topic)
        out = []
        for log_time, _, data in self.messages[topic]:
            if ch["message_encoding"] == "json":
                out.append((log_time, json.loads(bytes(data))))
            elif ch["message_encoding"] == "protobuf":
                out.append((log_time, pb_decode(ch["schema_name"], ch["schema_data"], data)))
            else:
                out.append((log_time, bytes(data)))
        return out

    def expect_typed(self, topic, schema_name):
        ch = self.channel(topic)
        require(ch["schema_name"] == schema_name,
                f"{topic}: schema is {ch['schema_name']!r}, expected {schema_name!r}")
        require(ch["message_encoding"] == "protobuf",
                f"{topic}: message encoding is {ch['message_encoding']!r}, expected 'protobuf'")
        return ch


def png_decode(data):
    """Minimal PNG decoder (8-bit gray/RGB/RGBA, non-interlaced, all 5 filters). Returns (w, h, channels, rows)."""
    import zlib
    data = bytes(data)
    require(data[:8] == b"\x89PNG\r\n\x1a\n", "image data is not a PNG")
    pos, idat, ihdr = 8, b"", None
    while pos < len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        if kind == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat += body
        pos += 12 + n
    require(ihdr is not None, "PNG has no IHDR")
    w, h, depth, ctype, _, _, interlace = ihdr
    require(depth == 8 and ctype in (0, 2, 6) and interlace == 0,
            f"PNG is depth {depth}, color type {ctype}, interlace {interlace}; checker reads 8-bit gray/RGB/RGBA")
    ch = {0: 1, 2: 3, 6: 4}[ctype]
    raw = zlib.decompress(idat)
    stride = w * ch
    require(len(raw) == h * (stride + 1), "PNG pixel data has the wrong length")
    rows, prev = [], bytearray(stride)
    for y in range(h):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - ch] if i >= ch else 0
            b = prev[i]
            c = prev[i - ch] if i >= ch else 0
            if f == 1: line[i] = (line[i] + a) & 255
            elif f == 2: line[i] = (line[i] + b) & 255
            elif f == 3: line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(bytes(line))
        prev = line
    return w, h, ch, rows


def yaw_of(q):
    return math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))


def angle_diff(a, b):
    return abs((a - b + math.pi) % (2 * math.pi) - math.pi)


def stamp_ns(ts):
    """protobuf Timestamp (seconds/nanos) or foxglove sec/nsec -> int ns"""
    sec = getattr(ts, "seconds", None)
    if sec is None:
        sec = getattr(ts, "sec", 0)
    nsec = getattr(ts, "nanos", None)
    if nsec is None:
        nsec = getattr(ts, "nsec", 0)
    return int(sec) * 1_000_000_000 + int(nsec)


def quat_equal(q, x, y, z, w, tol=1e-6):
    """q and -q are the same rotation."""
    a = (q.x, q.y, q.z, q.w)
    b = (x, y, z, w)
    return all(abs(p - r) <= tol for p, r in zip(a, b)) or all(abs(p + r) <= tol for p, r in zip(a, b))


# ---------------------------------------------------------------- live server

def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Server:
    """Starts solution.py with FOXGLOVE_PORT set and waits for the port to open."""

    def __init__(self, sol, py, startup_s=20):
        self.port = free_port()
        self.log = open(Path(sol) / ".server.log", "w+")
        env = dict(os.environ, FOXGLOVE_PORT=str(self.port), PYTHONUNBUFFERED="1")
        self.proc = subprocess.Popen([py, "solution.py"], cwd=sol, env=env,
                                     stdout=self.log, stderr=subprocess.STDOUT)
        deadline = time.time() + startup_s
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise Fail(f"solution.py exited ({self.proc.returncode}) before the server came up: "
                           f"{self.output()}")
            try:
                with socket.create_connection(("127.0.0.1", self.port), timeout=0.5):
                    return
            except OSError:
                time.sleep(0.2)
        self.stop()
        raise Fail(f"no server listening on 127.0.0.1:{self.port} (FOXGLOVE_PORT) after {startup_s}s")

    def output(self):
        self.log.flush()
        self.log.seek(0)
        return _tail(self.log.read())

    def stop(self):
        if self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(5)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.stop()


def parse_data(m):
    """Binary messageData -> (subscription_id, timestamp_ns, payload, arrival_monotonic) or None."""
    if isinstance(m, (bytes, bytearray)) and len(m) >= 13 and m[0] == 0x01:
        sid, ts = struct.unpack_from("<IQ", m, 1)
        return sid, ts, bytes(m[13:]), time.monotonic()
    return None


class Client:
    """Minimal foxglove.sdk.v1 client: enough for advertise, subscribe, services, params, publish."""

    def __init__(self, ws):
        self.ws = ws
        self.server_info = None
        self.channels = {}   # id -> channel dict
        self.services = {}   # name -> service dict
        self.json_ops = []   # every JSON message seen
        self.binary = []     # every binary message seen

    async def _recv(self, timeout):
        m = await asyncio.wait_for(self.ws.recv(), timeout)
        if isinstance(m, str):
            msg = json.loads(m)
            self.json_ops.append(msg)
            op = msg.get("op")
            if op == "serverInfo":
                self.server_info = msg
            elif op == "advertise":
                for ch in msg.get("channels", []):
                    self.channels[ch["id"]] = ch
            elif op == "unadvertise":
                for cid in msg.get("channelIds", []):
                    self.channels.pop(cid, None)
            elif op == "advertiseServices":
                for s in msg.get("services", []):
                    self.services[s["name"]] = s
            return msg
        self.binary.append(m)
        return m

    async def wait_for(self, pred, timeout, what):
        """Read until pred(msg) is truthy. Returns that message."""
        deadline = time.time() + timeout
        while True:
            left = deadline - time.time()
            if left <= 0:
                raise Fail(f"timed out after {timeout}s waiting for {what}")
            try:
                m = await self._recv(left)
            except asyncio.TimeoutError:
                raise Fail(f"timed out after {timeout}s waiting for {what}")
            if pred(m):
                return m

    async def channel_by_topic(self, topic, timeout=5):
        def find():
            return next((c for c in self.channels.values() if c["topic"] == topic), None)
        if find() is None:
            try:
                await self.wait_for(lambda m: find() is not None, timeout, f"channel {topic!r}")
            except Fail:
                seen = sorted(c["topic"] for c in self.channels.values())
                raise Fail(f"server never advertised {topic!r}; advertised: {seen or 'nothing'}")
        return find()

    async def subscribe(self, channel_id, sub_id=1):
        await self.ws.send(json.dumps({"op": "subscribe",
                                       "subscriptions": [{"id": sub_id, "channelId": channel_id}]}))

    async def messages(self, sub_id, n, timeout):
        """Collect n messageData payloads for a subscription. Returns [(timestamp_ns, payload)]."""
        got = []

        def is_data(m):
            d = parse_data(m)
            if d and d[0] == sub_id:
                got.append((d[1], d[2]))
            return len(got) >= n
        await self.wait_for(is_data, timeout, f"{n} messages on subscription {sub_id} (got {len(got)})")
        return got

    async def call_service(self, name, payload: bytes, encoding="json", call_id=1, timeout=5):
        if name not in self.services:
            try:
                await self.wait_for(lambda m: name in self.services, 5, f"service {name!r}")
            except Fail:
                raise Fail(f"server never advertised service {name!r}; services: {sorted(self.services) or 'none'}")
        sid = self.services[name]["id"]
        enc = encoding.encode()
        await self.ws.send(struct.pack("<BIII", 0x02, sid, call_id, len(enc)) + enc + payload)
        reply = {}

        def is_reply(m):
            if isinstance(m, (bytes, bytearray)) and m and m[0] == 0x03:
                s, c, elen = struct.unpack_from("<III", m, 1)
                if c == call_id:
                    reply["encoding"] = bytes(m[13:13 + elen]).decode()
                    reply["payload"] = bytes(m[13 + elen:])
                    return True
            if isinstance(m, dict) and m.get("op") == "serviceCallFailure" and m.get("callId") == call_id:
                raise Fail(f"service call to {name} failed: {m.get('message')}")
            return False
        await self.wait_for(is_reply, timeout, f"response from service {name!r}")
        return reply

    async def request(self, msg, reply_op, timeout=5):
        await self.ws.send(json.dumps(msg))
        rid = msg.get("id")
        return await self.wait_for(
            lambda m: isinstance(m, dict) and m.get("op") == reply_op and (rid is None or m.get("id") == rid),
            timeout, reply_op)

    async def client_advertise(self, chan_id, topic, encoding="json", schema_name=""):
        await self.ws.send(json.dumps({"op": "advertise", "channels": [
            {"id": chan_id, "topic": topic, "encoding": encoding, "schemaName": schema_name}]}))

    async def client_publish(self, chan_id, payload: bytes):
        await self.ws.send(struct.pack("<BI", 0x01, chan_id) + payload)


def connect(port, body, timeout=30):
    """Run `async body(client)` against ws://127.0.0.1:port."""
    import websockets

    async def go():
        async with websockets.connect(f"ws://127.0.0.1:{port}", subprotocols=[SUBPROTOCOL],
                                      max_size=None, open_timeout=10) as ws:
            c = Client(ws)
            await c.wait_for(lambda m: c.server_info is not None, 5, "serverInfo")
            return await body(c)
    try:
        return asyncio.run(asyncio.wait_for(go(), timeout))
    except asyncio.TimeoutError:
        raise Fail(f"live check took longer than {timeout}s")


def decode_ws_protobuf(channel, payload):
    require(channel.get("schemaEncoding") == "protobuf",
            f"{channel['topic']}: schema encoding {channel.get('schemaEncoding')!r}, expected 'protobuf'")
    return pb_decode(channel["schemaName"], b64decode(channel["schema"]), payload)


def sigterm_and_wait(proc, timeout=10):
    proc.send_signal(signal.SIGTERM)
    try:
        return proc.wait(timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        raise Fail(f"solution.py did not exit within {timeout}s of SIGTERM")


__all__ = [n for n in dir() if not n.startswith("_")] + ["math"]
