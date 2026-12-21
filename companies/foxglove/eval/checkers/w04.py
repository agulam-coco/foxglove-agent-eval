"""w04: replay replay_input.mcap to the live server at the original rate, looping: same topics, schemas,
bytes, and original log times; gaps between consecutive messages match the recording."""
from common import *

LISTEN_S = 6.5

def load_original():
    out, schemas = [], {}
    with open("replay_input.mcap", "rb") as f:
        for schema, channel, message in make_reader(f).iter_messages(log_time_order=True):
            out.append((channel.topic, message.log_time, bytes(message.data)))
            schemas[channel.topic] = (schema.name, schema.encoding, bytes(schema.data), channel.message_encoding)
    return out, schemas

def check(sol, py):
    orig, schemas = load_original()
    index = {(tp, lt): i for i, (tp, lt, _) in enumerate(orig)}
    with Server(sol, py) as srv:
        async def body(c):
            subs = {}
            for sid, topic in enumerate(sorted(schemas), start=1):
                ch = await c.channel_by_topic(topic)
                subs[sid] = (topic, ch)
                await c.subscribe(ch["id"], sid)
            got = []
            def collect(m):
                d = parse_data(m)
                if d and d[0] in subs:
                    got.append((subs[d[0]][0], d[1], d[2], d[3]))
                return False
            try:
                await c.wait_for(collect, LISTEN_S, "replay")
            except Fail:
                pass  # listening window over
            return subs, got
        subs, got = connect(srv.port, body, timeout=LISTEN_S + 20)
    for topic, ch in subs.values():
        name, enc, data, menc = schemas[topic]
        require(ch.get("schemaName") == name, f"{topic}: schema name {ch.get('schemaName')!r}, expected {name!r}")
        require(ch.get("encoding") == menc, f"{topic}: message encoding {ch.get('encoding')!r}, expected {menc!r}")
        require(ch.get("schemaEncoding") == enc, f"{topic}: schema encoding {ch.get('schemaEncoding')!r}, expected {enc!r}")
        sent = ch.get("schema", "")
        same = (b64decode(sent) == data) if enc == "protobuf" else (json.loads(sent) == json.loads(data))
        require(same, f"{topic}: advertised schema differs from the recording's schema")
    require(len(got) >= int(1.5 * len(orig)),
            f"received {len(got)} messages in {LISTEN_S}s; the recording has {len(orig)} over 2.5s, so it should loop")
    for topic, ts, payload, _ in got:
        i = index.get((topic, ts))
        require(i is not None, f"{topic}: message timestamp {ts} isn't an original log time (send each with its recorded log time)")
        require(orig[i][2] == payload, f"{topic} at {ts}: payload bytes differ from the recording")
    errs = []
    for (ta, sa, _, aa), (tb, sb, _, ab) in zip(got, got[1:]):
        ia, ib = index[(ta, sa)], index[(tb, sb)]
        if ib == ia + 1:
            rec_gap = (orig[ib][1] - orig[ia][1]) / 1e9
            errs.append(abs((ab - aa) - rec_gap))
    require(len(errs) >= 20, f"only {len(errs)} consecutive pairs arrived in recording order")
    errs.sort()
    med, p90 = errs[len(errs) // 2], errs[int(len(errs) * 0.9)]
    require(med <= 0.025 and p90 <= 0.060,
            f"timing doesn't match the recording: median gap error {med*1000:.0f} ms, 90th percentile {p90*1000:.0f} ms "
            f"(allowed 25 / 60 ms)")

main(check)
