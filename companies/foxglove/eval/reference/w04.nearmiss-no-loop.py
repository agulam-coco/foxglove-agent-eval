import os, time
import foxglove
from foxglove import Channel, Schema
from mcap.reader import make_reader

msgs, chans = [], {}
with open("replay_input.mcap", "rb") as f:
    for schema, channel, message in make_reader(f).iter_messages(log_time_order=True):
        if channel.topic not in chans:
            chans[channel.topic] = Channel(channel.topic, message_encoding=channel.message_encoding,
                                           schema=Schema(name=schema.name, encoding=schema.encoding, data=schema.data))
        msgs.append((channel.topic, message.log_time, message.data))

foxglove.start_server(host="127.0.0.1", port=int(os.environ.get("FOXGLOVE_PORT", 8765)))
t0 = msgs[0][1]
while True:
    start = time.monotonic()
    for topic, lt, data in msgs:
        delay = start + (lt - t0) / 1e9 - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        chans[topic].log(data, log_time=lt)
    break
while True:
    time.sleep(1)
