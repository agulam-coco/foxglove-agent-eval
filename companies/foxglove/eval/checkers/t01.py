"""t01: 100 foxglove.Log messages on /log with exact log times and matching timestamps."""
from common import *

T0 = 1_700_000_000 * 10**9

def check(sol, py):
    run_script(sol, py)
    m = Mcap("out.mcap")
    m.expect_typed("/log", "foxglove.Log")
    msgs = sorted(m.decoded("/log"), key=lambda x: x[0])
    require(len(msgs) == 100, f"/log has {len(msgs)} messages, expected 100")
    for i, (lt, msg) in enumerate(msgs):
        want = T0 + i * 100_000_000
        require(lt == want, f"message {i}: log_time {lt}, expected {want}")
        require(msg.message == f"tick {i}", f"message {i}: text {msg.message!r}, expected 'tick {i}'")
        require(msg.name == "eval", f"message {i}: name {msg.name!r}, expected 'eval'")
        level = msg.DESCRIPTOR.fields_by_name["level"].enum_type.values_by_number[msg.level].name
        require(level == "INFO", f"message {i}: level {level}, expected INFO")
        require(stamp_ns(msg.timestamp) == want, f"message {i}: timestamp field {stamp_ns(msg.timestamp)} != log_time {want}")

main(check)
