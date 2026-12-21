import struct, zlib
import foxglove
from foxglove.messages import (CompressedImage, CameraCalibration, ImageAnnotations, CircleAnnotation, TextAnnotation,
                               Point2, Color, Timestamp)

def parse_yaml(path):
    out = {}
    for line in open(path):
        line = line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        k, v = (s.strip() for s in line.split(":", 1))
        if v.startswith("["):
            out[k] = [float(x) for x in v.strip("[]").split(",")]
        else:
            try:
                out[k] = int(v)
            except ValueError:
                out[k] = v
    return out

def png(w, h, rgb):
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))

cal = parse_yaml("calibration.yaml")
W, H, Kc = cal["image_width"], cal["image_height"], cal["camera_matrix"]
fx, cx, fy, cy = Kc[0], Kc[2], Kc[4], Kc[5]
T0 = 1_700_000_000 * 10**9
with foxglove.open_mcap("out.mcap", allow_overwrite=True):
    for k in range(3):
        t = T0 + k * 100_000_000
        ts = Timestamp(sec=t // 10**9, nsec=t % 10**9)
        foxglove.log("/camera/image", CompressedImage(timestamp=ts, frame_id="camera_front", format="png",
                                                      data=png(W, H, (80 * k, 128, 255 - 80 * k))), log_time=t)
        foxglove.log("/camera/calibration", CameraCalibration(
            timestamp=ts, frame_id="camera_front", width=W, height=H, distortion_model=cal["distortion_model"],
            D=cal["distortion_coefficients"], K=Kc, R=[1, 0, 0, 0, 1, 0, 0, 0, 1],
            P=[fx, 0, cx, 0, 0, fy, cy, 0, 0, 0, 1, 0]), log_time=t)
        foxglove.log("/camera/annotations", ImageAnnotations(
            circles=[CircleAnnotation(timestamp=ts, position=Point2(x=cx, y=cy), diameter=20, thickness=2,
                                      outline_color=Color(r=1, g=0, b=0, a=1))],
            texts=[TextAnnotation(timestamp=ts, position=Point2(x=10, y=20), text=f"frame {k}", font_size=14,
                                  text_color=Color(r=1, g=1, b=1, a=1))]), log_time=t)
