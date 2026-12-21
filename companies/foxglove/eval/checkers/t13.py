"""t13: 2000 JSON messages on /counter, written with LZ4 chunk compression and chunks of at most 64 KiB."""
from common import *

def check(sol, py):
    run_script(sol, py)
    m = Mcap("out.mcap")
    require(m.summary is not None, "out.mcap has no summary section")
    chunks = m.summary.chunk_indexes
    require(len(chunks) >= 2, f"out.mcap has {len(chunks)} chunk(s); with 64 KiB chunks and this data there should be several")
    comps = {c.compression for c in chunks}
    require(comps == {"lz4"}, f"chunk compression is {sorted(comps)}, expected only 'lz4'")
    biggest = max(c.uncompressed_size for c in chunks)
    require(biggest <= 64 * 1024 + 4096, f"largest chunk is {biggest} bytes uncompressed, expected about 64 KiB or less")
    msgs = m.decoded("/counter")
    require(len(msgs) == 2000, f"/counter has {len(msgs)} messages, expected 2000")
    require(sorted(d["n"] for _, d in msgs) == list(range(2000)), "/counter values aren't n = 0..1999")

main(check)
