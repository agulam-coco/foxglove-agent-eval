import math, os, threading, time
import foxglove
from foxglove import Parameter, ParameterType
from foxglove.websocket import Capability, ServerListener

lock = threading.Lock()
params = {"rate_hz": 10.0, "amplitude": 2.0, "frequency_hz": 0.5}

def as_params(names=None):
    return [Parameter(k, value=float(v), type=ParameterType.Float64) for k, v in params.items() if not names or k in names]

class Params(ServerListener):
    def on_get_parameters(self, client, param_names, request_id=None):
        with lock:
            return as_params(param_names)

    def on_set_parameters(self, client, parameters, request_id=None):
        with lock:
            for p in parameters:
                v = p.get_value()
                if p.name not in params or not isinstance(v, (int, float)):
                    continue
                if p.name == "rate_hz" and not 1 <= v <= 100:
                    continue
                params[p.name] = float(v)
            return as_params()

foxglove.start_server(host="127.0.0.1", port=int(os.environ.get("FOXGLOVE_PORT", 8765)),
                      capabilities=[Capability.Parameters], server_listener=Params())
t0 = time.monotonic()
while True:
    with lock:
        rate, amp, f = params["rate_hz"], params["amplitude"], params["frequency_hz"]
    t = time.monotonic() - t0
    foxglove.log("/signal", {"t": t, "value": amp * math.sin(2 * math.pi * f * t)})
    time.sleep(1.0 / rate)
