"""t11: 5 RawImage frames on /camera/image, 64x48 rgb8, pixel (x, y) in frame f = (4x, 5y, 50f)."""
from common import *

W, H = 64, 48

def check(sol, py):
    run_script(sol, py)
    m = Mcap("out.mcap")
    m.expect_typed("/camera/image", "foxglove.RawImage")
    msgs = sorted(m.decoded("/camera/image"), key=lambda x: x[0])
    require(len(msgs) == 5, f"/camera/image has {len(msgs)} frames, expected 5")
    for f, (_, img) in enumerate(msgs):
        require((img.width, img.height) == (W, H), f"frame {f}: size {img.width}x{img.height}, expected {W}x{H}")
        require(img.encoding == "rgb8", f"frame {f}: encoding {img.encoding!r}, expected 'rgb8'")
        require(img.step == W * 3, f"frame {f}: step {img.step}, expected {W*3}")
        require(img.frame_id == "camera", f"frame {f}: frame_id {img.frame_id!r}, expected 'camera'")
        require(len(img.data) == W * H * 3, f"frame {f}: {len(img.data)} data bytes, expected {W*H*3}")
        for x, y in ((0, 0), (63, 0), (0, 47), (31, 20), (63, 47)):
            o = y * img.step + x * 3
            got = tuple(img.data[o:o + 3])
            want = (4 * x, 5 * y, 50 * f)
            require(got == want, f"frame {f}: pixel ({x}, {y}) is {got}, expected {want}")

main(check)
