<!-- Foxglove Python SDK skill file, v1 (2026-12-20). v0 -> v1 changes came only from basics-tier traces
     (run tune-skill-v0): exact ServerListener signatures (t14, t19 searched the SDK source for them) and
     how to test a server without touching other processes (t14, t17, t19 collided on hard-coded ports).
     Original note: written Written from the public foxglove-sdk 0.34.0
     package (type stubs and docstrings). Used as CLAUDE.md for the "skill" arm. Tuned on the basics tier
     only, then frozen (hash in eval.json). -->

# Foxglove Python SDK: working notes for coding agents

Package: `pip install foxglove-sdk` (import name `foxglove`). These notes match 0.34.0. If the installed
version differs, check the stubs in `site-packages/foxglove/_foxglove_py/*.pyi`. They are the most
accurate reference offline.

## Mental model
- You create **channels** (topic + encoding + schema) and **log** messages to them.
- **Sinks** receive the messages: an MCAP file (`foxglove.open_mcap`) and/or a live WebSocket server
  (`foxglove.start_server`). Every sink on a context gets every channel on that context.
- There is one global context by default. Use `foxglove.Context()` to route different channels to
  different sinks.

## Logging
- Quick path: `foxglove.log(topic, msg, log_time=None)`. The first call on a topic fixes its type:
  a `foxglove.messages.*` object makes a typed protobuf channel (schema `foxglove.<Type>`), a dict
  makes a schemaless JSON channel, and bytes or str make a raw channel. Don't mix types on one topic.
- `log_time` is an **int of nanoseconds since the Unix epoch**. If you leave it out, it's the wall clock.
  When converting recorded data, always pass the recorded time as `log_time`.
- Typed channels with options: `from foxglove.channels import PoseInFrameChannel` (one per message
  type, named `<Type>Channel`). They accept `context=` and `metadata={str: str}`.
- Generic channel: `foxglove.Channel(topic, schema=..., message_encoding=..., metadata=..., context=...)`.
  - `schema=<dict>` is treated as a JSON Schema, but it gets an auto-generated name like `schema-abc123`.
  - To name a JSON schema: `schema=foxglove.Schema(name="MyType", encoding="jsonschema",
    data=json.dumps(js).encode())` plus `message_encoding="json"`. Then `ch.log(dict)` serializes for you.

## Message types (`foxglove.messages`)
- Constructors are keyword-only: `Vector3(x=, y=, z=)`, `Quaternion(x=, y=, z=, w=)`,
  `Pose(position=, orientation=)`. Identity rotation is `Quaternion(x=0, y=0, z=0, w=1)`. Always set
  the orientation explicitly.
- Time fields take `foxglove.messages.Timestamp(sec=..., nsec=...)`. Build it from ns:
  `Timestamp(sec=t // 10**9, nsec=t % 10**9)`.
- Yaw (about z) to quaternion: `Quaternion(x=0, y=0, z=sin(yaw/2), w=cos(yaw/2))`.
- Enums are CamelCase members: `LogLevel.Info`, `PackedElementFieldNumericType.Float32`.
- Common types: `Log`, `PoseInFrame`, `PosesInFrame`, `FrameTransform`, `FrameTransforms`
  (`parent_frame_id`, `child_frame_id`, `translation`, `rotation`), `SceneUpdate` -> `SceneEntity`
  (`id`, `frame_id`, `cubes`, `spheres`, `lines`, ...) -> `CubePrimitive(pose=, size=Vector3, color=Color(r,g,b,a))`
  with colors in 0..1, `RawImage(width, height, encoding="rgb8", step=width*3, data=bytes)`,
  `CompressedImage`, `PointCloud(frame_id, pose, point_stride, fields=[PackedElementField(name, offset, type)], data)`,
  `LocationFix`, `LaserScan`, `Grid`.

## MCAP files
- `with foxglove.open_mcap("out.mcap", allow_overwrite=True) as w:`. It raises if the file exists and
  `allow_overwrite` is not set.
- **Close the writer** (`with` block or `w.close()`). An unclosed file has no summary section, and some
  tools reject it. Ending the process with SIGTERM or `os._exit` skips the `with` exit. To stop cleanly
  on SIGTERM, install a `signal.signal(SIGTERM, ...)` handler that sets a flag, let the loop exit, and
  let the `with` block close the file.
- Metadata: `w.write_metadata(name, {str: str})`. An empty dict writes nothing.
- Attachments: `w.attach(log_time=ns, create_time=ns, name=..., media_type=..., data=bytes)`.
- Options: `from foxglove.mcap import MCAPWriteOptions, MCAPCompression` and then
  `open_mcap(..., writer_options=MCAPWriteOptions(compression=MCAPCompression.Lz4, chunk_size=65536))`.
  The default is Zstd with 1 MiB chunks. `compression=None` disables compression.
- Two files with different topics: give each its own `Context()`, create the channels with
  `context=ctx`, and open each file with `context=ctx`. Or pass `channel_filter=lambda ch: ch.topic == "/x"`
  to `open_mcap` (it receives a `ChannelDescriptor`).
- Logging from threads is fine. Join the threads before the writer closes.

## Live WebSocket server
- `server = foxglove.start_server(name=, host="127.0.0.1", port=8765, capabilities=[...],
  supported_encodings=[...], services=[...], server_listener=...)`. It returns immediately, so keep
  the main thread alive (`while True: time.sleep(1)`). Use `server.stop()` to shut down.
- Bind to 127.0.0.1 unless the user asks otherwise.
- Capabilities live in `foxglove.websocket.Capability`: `ClientPublish`, `Parameters`, `Services`,
  `Time`, `ConnectionGraph`.
- **Clients publishing to you** (teleop): `Capability.ClientPublish` **and** `supported_encodings=["json"]`
  (or whatever they send). Subclass `foxglove.websocket.ServerListener`.
  `on_client_advertise(client, channel)` gives you `channel.id` and `channel.topic`.
  `on_message_data(client, client_channel_id, data: bytes)` gives only the id, so keep your own
  `(client.id, channel.id) -> topic` map.
- **Teleop panel rate:** it publishes at 1 Hz by default while a button is held, so any stop-on-silence timeout must be well over 1 s.
- **Services**: `foxglove.Service(name, schema=foxglove.ServiceSchema(name="..."), handler=fn)`, where
  `fn(request) -> bytes` and `request.payload` holds the raw request bytes (decode JSON yourself).
  Add `Capability.Services` and `supported_encodings=["json"]` for JSON calls.
- **Parameters**: `Capability.Parameters`, and implement `on_get_parameters(client, param_names, request_id=None)`
  and `on_set_parameters(client, parameters, request_id=None)` on a `ServerListener`, each returning
  `list[foxglove.Parameter]`. The SDK stores nothing, so keep the values yourself (with a lock).
  `Parameter(name, value=...)` infers the type. Read incoming values with `p.get_value()`. Return all
  current parameters from `on_set_parameters`.
- Callbacks run on SDK threads. Keep them short and don't block.
- `ServerListener` callbacks you're most likely to need (all optional; override only what you use):
  ```python
  class Listener(foxglove.websocket.ServerListener):
      def on_subscribe(self, client, channel): ...            # channel.id, channel.topic
      def on_unsubscribe(self, client, channel): ...
      def on_client_advertise(self, client, channel): ...     # channel.id, .topic, .encoding, .schema_name
      def on_client_unadvertise(self, client, client_channel_id): ...
      def on_message_data(self, client, client_channel_id, data: bytes): ...
      def on_get_parameters(self, client, param_names, request_id=None) -> list[Parameter]: ...
      def on_set_parameters(self, client, parameters, request_id=None) -> list[Parameter]: ...
  ```
  `client.id` is an int. Client channel ids are only unique per client.

## Testing a server you wrote
- Use the port from the environment (`FOXGLOVE_PORT`) if one is set, or pick a free one. Don't assume
  8765 is free.
- Start it in the background, keep its PID (`python solution.py & P=$!`), check the port opens, then
  `kill $P`. Only stop processes you started. Never `pkill`/`killall` by name; other programs on the
  machine may match.
- To talk to it without extra packages, a raw-socket WebSocket client works. The subprotocol is
  `foxglove.sdk.v1` (the older `foxglove.websocket.v1` is rejected). The server sends a JSON `serverInfo`
  first, then `advertise`.

## Before you finish
- Run the script. For files, check that it exits 0 and the file is non-empty. For servers, check that
  the port opens.
- Don't add dependencies the user didn't ask for. The SDK and the standard library cover all of the above.
