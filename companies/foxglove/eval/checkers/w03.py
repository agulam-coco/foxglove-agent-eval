"""w03: 3 frames: PNG CompressedImage + CameraCalibration (from calibration.yaml) + ImageAnnotations,
same frame_id and same timestamp per frame."""
from common import *

T0 = 1_700_000_000 * 10**9
K = [525.0, 0.0, 319.5, 0.0, 525.0, 239.5, 0.0, 0.0, 1.0]
D = [0.12, -0.25, 0.001, 0.0005, 0.0]
P = [525.0, 0.0, 319.5, 0.0, 0.0, 525.0, 239.5, 0.0, 0.0, 0.0, 1.0, 0.0]
R = [1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0]

def vec_eq(a, b, tol=1e-9):
    return len(a) == len(b) and all(abs(x - y) <= tol for x, y in zip(a, b))

def check(sol, py):
    run_script(sol, py)
    m = Mcap("out.mcap")
    m.expect_typed("/camera/image", "foxglove.CompressedImage")
    m.expect_typed("/camera/calibration", "foxglove.CameraCalibration")
    m.expect_typed("/camera/annotations", "foxglove.ImageAnnotations")
    imgs = sorted(m.decoded("/camera/image"), key=lambda x: x[0])
    cals = sorted(m.decoded("/camera/calibration"), key=lambda x: x[0])
    anns = sorted(m.decoded("/camera/annotations"), key=lambda x: x[0])
    require(len(imgs) == len(cals) == len(anns) == 3,
            f"expected 3 messages per topic; got image {len(imgs)}, calibration {len(cals)}, annotations {len(anns)}")
    for k in range(3):
        t = T0 + k * 100_000_000
        (li, img), (lc, cal), (la, ann) = imgs[k], cals[k], anns[k]
        require(li == lc == la == t, f"frame {k}: log times {li}/{lc}/{la}, expected all {t}")
        require(stamp_ns(img.timestamp) == t and stamp_ns(cal.timestamp) == t,
                f"frame {k}: image/calibration timestamps must equal {t}")
        require(img.frame_id == "camera_front" and cal.frame_id == "camera_front",
                f"frame {k}: frame_ids image={img.frame_id!r} calibration={cal.frame_id!r}, both must be 'camera_front'")
        require(img.format == "png", f"frame {k}: image format {img.format!r}, expected 'png'")
        w, h, ch, rows = png_decode(img.data)
        require((w, h) == (640, 480), f"frame {k}: PNG is {w}x{h}, expected 640x480 (from calibration.yaml)")
        want = (80 * k, 128, 255 - 80 * k)
        for x, y in ((0, 0), (639, 479), (320, 240)):
            px = tuple(rows[y][x * ch:x * ch + 3]) if ch >= 3 else (rows[y][x],) * 3
            require(px == want, f"frame {k}: pixel ({x},{y}) is {px}, expected {want}")
        require((cal.width, cal.height) == (640, 480), f"frame {k}: calibration size {cal.width}x{cal.height}")
        require(cal.distortion_model == "plumb_bob", f"frame {k}: distortion_model {cal.distortion_model!r}")
        require(vec_eq(list(cal.K), K), f"frame {k}: K {list(cal.K)} doesn't match camera_matrix")
        require(vec_eq(list(cal.D), D), f"frame {k}: D {list(cal.D)} doesn't match distortion_coefficients")
        require(vec_eq(list(cal.P), P), f"frame {k}: P {list(cal.P)}, expected {P}")
        require(vec_eq(list(cal.R), R), f"frame {k}: R should be identity, got {list(cal.R)}")
        require(len(ann.circles) == 1 and len(ann.texts) == 1, f"frame {k}: need 1 circle and 1 text annotation")
        c, tx = ann.circles[0], ann.texts[0]
        require(close(c.position.x, 319.5) and close(c.position.y, 239.5) and close(c.diameter, 20),
                f"frame {k}: circle at ({c.position.x}, {c.position.y}) d={c.diameter}, expected principal point (319.5, 239.5) d=20")
        require(tx.text == f"frame {k}" and close(tx.position.x, 10) and close(tx.position.y, 20),
                f"frame {k}: text {tx.text!r} at ({tx.position.x}, {tx.position.y}), expected 'frame {k}' at (10, 20)")
        require(stamp_ns(c.timestamp) == t and stamp_ns(tx.timestamp) == t,
                f"frame {k}: annotation timestamps must equal the image timestamp {t}")

main(check)
