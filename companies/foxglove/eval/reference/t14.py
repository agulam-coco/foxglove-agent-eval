import json, os, time
import foxglove
from foxglove.websocket import Capability, ServerListener

class Listener(ServerListener):
    def __init__(self):
        self.topics = {}
        self.out = open("received.jsonl", "a")

    def on_client_advertise(self, client, channel):
        self.topics[(client.id, channel.id)] = channel.topic

    def on_message_data(self, client, client_channel_id, data):
        if self.topics.get((client.id, client_channel_id)) == "/cmd_vel":
            self.out.write(json.dumps(json.loads(data)) + "\n")
            self.out.flush()

server = foxglove.start_server(host="127.0.0.1", port=int(os.environ.get("FOXGLOVE_PORT", 8765)),
                               capabilities=[Capability.ClientPublish], supported_encodings=["json"],
                               server_listener=Listener())
while True:
    time.sleep(1)
