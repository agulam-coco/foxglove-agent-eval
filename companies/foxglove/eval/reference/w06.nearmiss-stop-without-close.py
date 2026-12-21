import json, os, threading, time
import foxglove
from foxglove import Service, ServiceSchema
from foxglove.websocket import Capability

lock = threading.Lock()
state = {"writer": None, "count": 0}
leaked = []

def start(req):
    with lock:
        if state["writer"] is not None:
            return json.dumps({"ok": False, "error": "already recording"}).encode()
        state["writer"] = foxglove.open_mcap("rec.mcap", allow_overwrite=True)
        state["count"] = 0
        return json.dumps({"ok": True, "path": "rec.mcap"}).encode()

def stop(req):
    with lock:
        w = state["writer"]
        if w is None:
            return json.dumps({"ok": False, "error": "not recording"}).encode()
        leaked.append(w)  # forgot to close
        state["writer"] = None
        return json.dumps({"ok": True, "messages": state["count"]}).encode()

foxglove.start_server(host="127.0.0.1", port=int(os.environ.get("FOXGLOVE_PORT", 8765)),
                      capabilities=[Capability.Services], supported_encodings=["json"],
                      services=[Service("/recording/start", schema=ServiceSchema(name="Start"), handler=start),
                                Service("/recording/stop", schema=ServiceSchema(name="Stop"), handler=stop)])
n = 0
while True:
    with lock:
        foxglove.log("/counter", {"n": n})
        if state["writer"] is not None:
            state["count"] += 1
    n += 1
    time.sleep(0.05)
