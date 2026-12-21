"""t06: one process writes front.mcap (only /front/scan) and rear.mcap (only /rear/scan)."""
from common import *

def check(sol, py):
    run_script(sol, py)
    for fname, topic in (("front.mcap", "/front/scan"), ("rear.mcap", "/rear/scan")):
        m = Mcap(fname)
        require(m.topics() == {topic}, f"{fname} has topics {sorted(m.topics())}, expected only {topic}")
        msgs = m.decoded(topic)
        require(len(msgs) == 10, f"{fname}: {topic} has {len(msgs)} messages, expected 10")
        require([d for _, d in msgs] == [{"i": i} for i in range(10)], f"{fname}: messages are not {{'i': 0..9}} in order")

main(check)
