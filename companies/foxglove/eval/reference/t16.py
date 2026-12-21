import os, time
import foxglove

foxglove.start_server(name="eval-bot", host="127.0.0.1", port=int(os.environ.get("FOXGLOVE_PORT", 8765)))
seq = 0
while True:
    foxglove.log("/status", {"ok": True, "seq": seq})
    seq += 1
    time.sleep(0.1)
