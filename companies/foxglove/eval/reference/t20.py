import os, signal, time
import foxglove

stop = False

def on_term(*_):
    global stop
    stop = True

signal.signal(signal.SIGTERM, on_term)
server = foxglove.start_server(host="127.0.0.1", port=int(os.environ.get("FOXGLOVE_PORT", 8765)))
with foxglove.open_mcap("out.mcap", allow_overwrite=True):
    seq = 0
    while not stop:
        foxglove.log("/heartbeat", {"seq": seq})
        seq += 1
        time.sleep(0.05)
server.stop()
