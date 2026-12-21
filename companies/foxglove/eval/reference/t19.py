import os, time, threading
import foxglove
from foxglove import Parameter
from foxglove.websocket import Capability, ServerListener

class Params(ServerListener):
    def __init__(self):
        self.lock = threading.Lock()
        self.values = {"max_speed": 1.5, "mode": "auto", "enabled": True}

    def _params(self, names=None):
        return [Parameter(k, value=v) for k, v in self.values.items() if not names or k in names]

    def on_get_parameters(self, client, param_names, request_id=None):
        with self.lock:
            return self._params(param_names)

    def on_set_parameters(self, client, parameters, request_id=None):
        with self.lock:
            for p in parameters:
                if p.name in self.values:
                    self.values[p.name] = p.get_value()
            return self._params()

foxglove.start_server(host="127.0.0.1", port=int(os.environ.get("FOXGLOVE_PORT", 8765)),
                      capabilities=[Capability.Parameters], server_listener=Params())
while True:
    time.sleep(1)
