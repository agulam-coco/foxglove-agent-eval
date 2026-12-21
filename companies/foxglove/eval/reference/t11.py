import foxglove
from foxglove.messages import RawImage

W, H = 64, 48
with foxglove.open_mcap("out.mcap", allow_overwrite=True):
    for f in range(5):
        data = bytes(v for y in range(H) for x in range(W) for v in (4 * x, 5 * y, 50 * f))
        foxglove.log("/camera/image", RawImage(frame_id="camera", width=W, height=H, encoding="rgb8",
                                               step=W * 3, data=data))
