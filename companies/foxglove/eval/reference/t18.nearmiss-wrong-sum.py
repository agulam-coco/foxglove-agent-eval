import json, os, time
import foxglove
from foxglove import Service, ServiceSchema
from foxglove.websocket import Capability

def add(req):
    d = json.loads(req.payload)
    return json.dumps({"sum": d["a"] - d["b"]}).encode()

foxglove.start_server(host="127.0.0.1", port=int(os.environ.get("FOXGLOVE_PORT", 8765)),
                      capabilities=[Capability.Services], supported_encodings=["json"],
                      services=[Service("/add_two_ints", schema=ServiceSchema(name="AddTwoInts"), handler=add)])
while True:
    time.sleep(1)
