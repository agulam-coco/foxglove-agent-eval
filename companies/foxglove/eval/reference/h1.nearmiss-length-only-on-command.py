import json, os, time
import foxglove
from foxglove.websocket import Capability, ServerListener
from winch_sim import Winch

winch = Winch()
state = {"v": 0.0, "at": 0.0}
TIMEOUT = 1.5


class Teleop(ServerListener):
    def on_message_data(self, client, client_channel_id, data):
        state.update(v=-json.loads(data)["linear"]["x"], at=time.monotonic())   # up pays in
        foxglove.log("/winch", {"line_out_m": winch.length()})


foxglove.start_server(host="127.0.0.1", port=int(os.environ.get("FOXGLOVE_PORT", 8765)),
                      capabilities=[Capability.ClientPublish], supported_encodings=["json"], server_listener=Teleop())
while True:
    winch.set_speed(state["v"] if time.monotonic() - state["at"] <= TIMEOUT else 0)
    time.sleep(0.05)
