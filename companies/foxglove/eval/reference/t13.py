import foxglove
from foxglove.mcap import MCAPWriteOptions, MCAPCompression

opts = MCAPWriteOptions(compression=MCAPCompression.Lz4, chunk_size=64 * 1024)
with foxglove.open_mcap("out.mcap", allow_overwrite=True, writer_options=opts):
    for n in range(2000):
        foxglove.log("/counter", {"n": n, "pad": "x" * 100})
