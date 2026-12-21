import json
import foxglove
from foxglove import Channel, Schema

schema = {"type": "object",
          "properties": {"voltage": {"type": "number"}, "percent": {"type": "number"}},
          "required": ["voltage", "percent"]}
with foxglove.open_mcap("out.mcap", allow_overwrite=True):
    ch = Channel("/battery", message_encoding="json",
                 schema=Schema(name="BatteryState", encoding="jsonschema", data=json.dumps(schema).encode()))
    for i in range(20):
        ch.log({"voltage": 12.6 - 0.01 * i, "percent": 100 - i})
