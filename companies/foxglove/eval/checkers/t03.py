"""t03: /battery JSON channel with a JSON Schema named BatteryState, 20 messages."""
from common import *

def check(sol, py):
    run_script(sol, py)
    m = Mcap("out.mcap")
    ch = m.channel("/battery")
    require(ch["message_encoding"] == "json", f"/battery message encoding {ch['message_encoding']!r}, expected 'json'")
    require(ch["schema_encoding"] == "jsonschema", f"/battery schema encoding {ch['schema_encoding']!r}, expected 'jsonschema'")
    require(ch["schema_name"] == "BatteryState", f"/battery schema name {ch['schema_name']!r}, expected 'BatteryState'")
    try:
        schema = json.loads(bytes(ch["schema_data"]))
    except ValueError:
        raise Fail("/battery schema data is not valid JSON")
    props = schema.get("properties", {})
    for k in ("voltage", "percent"):
        require(k in props, f"schema has no property {k!r}")
        require(props[k].get("type") == "number", f"schema property {k!r} type {props[k].get('type')!r}, expected 'number'")
        require(k in schema.get("required", []), f"schema doesn't list {k!r} as required")
    msgs = m.decoded("/battery")
    require(len(msgs) == 20, f"/battery has {len(msgs)} messages, expected 20")
    for i, (_, d) in enumerate(msgs):
        require(close(d.get("voltage"), 12.6 - 0.01 * i, 1e-9), f"message {i}: voltage {d.get('voltage')}, expected {12.6 - 0.01*i}")
        require(close(d.get("percent"), 100 - i, 1e-9), f"message {i}: percent {d.get('percent')}, expected {100 - i}")

main(check)
