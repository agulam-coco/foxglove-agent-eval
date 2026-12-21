"""w05: Wi-Fi scans -> /wifi/markers SceneUpdate per scan: sphere per BSSID placed by RSSI distance and bearing,
colored by strength, SSID label above it, deletions for networks that dropped out, plus world->wifi_base on /tf."""
from common import *

GREEN, YELLOW, RED = (0, 1, 0, 1), (1, 1, 0, 1), (1, 0, 0, 1)

def color_for(rssi):
    return GREEN if rssi >= -60 else YELLOW if rssi >= -75 else RED

def check(sol, py):
    scans = [json.loads(l) for l in open("wifi_scans.jsonl") if l.strip()]
    run_script(sol, py)
    m = Mcap("out.mcap")
    m.expect_typed("/wifi/markers", "foxglove.SceneUpdate")
    ups = sorted(m.decoded("/wifi/markers"), key=lambda x: x[0])
    require(len(ups) == len(scans), f"/wifi/markers has {len(ups)} messages, expected one per scan ({len(scans)})")
    prev = set()
    for k, (scan, (lt, up)) in enumerate(zip(scans, ups)):
        t = round(scan["t"] * 1e9)
        require(lt == t, f"scan {k}: log_time {lt}, expected the scan time {t}")
        ents = {e.id: e for e in up.entities}
        cur = {r["bssid"] for r in scan["readings"]}
        require(set(ents) == cur, f"scan {k}: entity ids {sorted(ents)}, expected the BSSIDs in the scan {sorted(cur)}")
        for r in scan["readings"]:
            e = ents[r["bssid"]]
            require(e.frame_id == "wifi_base", f"scan {k} {r['ssid']}: frame_id {e.frame_id!r}, expected 'wifi_base'")
            require(stamp_ns(e.timestamp) == t, f"scan {k} {r['ssid']}: entity timestamp != scan time")
            d = 10 ** ((-40 - r["rssi_dbm"]) / 25)
            b = math.radians(r["bearing_deg"])
            x, y = d * math.cos(b), d * math.sin(b)
            require(len(e.spheres) == 1, f"scan {k} {r['ssid']}: needs exactly 1 sphere")
            s = e.spheres[0]
            require(close(s.pose.position.x, x, 1e-6) and close(s.pose.position.y, y, 1e-6) and close(s.pose.position.z, 0, 1e-9),
                    f"scan {k} {r['ssid']} (rssi {r['rssi_dbm']}, bearing {r['bearing_deg']}): sphere at "
                    f"({s.pose.position.x:.3f}, {s.pose.position.y:.3f}, {s.pose.position.z:.3f}), expected ({x:.3f}, {y:.3f}, 0)")
            require(all(close(v, 0.3) for v in (s.size.x, s.size.y, s.size.z)), f"scan {k} {r['ssid']}: sphere diameter should be 0.3")
            col = (s.color.r, s.color.g, s.color.b, s.color.a)
            require(col == color_for(r["rssi_dbm"]), f"scan {k} {r['ssid']} (rssi {r['rssi_dbm']}): color {col}, expected {color_for(r['rssi_dbm'])}")
            require(len(e.texts) == 1, f"scan {k} {r['ssid']}: needs exactly 1 text label")
            tx = e.texts[0]
            require(tx.text == r["ssid"] and tx.billboard, f"scan {k}: label {tx.text!r} (billboard={tx.billboard}), expected {r['ssid']!r} billboarded")
            require(close(tx.pose.position.x, x, 1e-6) and close(tx.pose.position.y, y, 1e-6) and close(tx.pose.position.z, 0.3, 1e-9),
                    f"scan {k} {r['ssid']}: label should sit 0.3 m above its sphere")
        dels = {dl.id for dl in up.deletions}
        dtype = {up.deletions[0].DESCRIPTOR.fields_by_name["type"].enum_type.values_by_number[dl.type].name for dl in up.deletions} if up.deletions else set()
        require(dels == prev - cur, f"scan {k}: deletions {sorted(dels)}, expected the networks that dropped out {sorted(prev - cur)}")
        require(dtype <= {"MATCHING_ID"}, f"scan {k}: deletions should be by matching id, got {sorted(dtype)}")
        prev = cur
    # static transform
    tfch = m.channel("/tf")
    require(tfch["schema_name"] in ("foxglove.FrameTransform", "foxglove.FrameTransforms"), f"/tf schema {tfch['schema_name']!r}")
    found = []
    for lt, msg in m.decoded("/tf"):
        for tf in (msg.transforms if tfch["schema_name"].endswith("s") else [msg]):
            if (tf.parent_frame_id, tf.child_frame_id) == ("world", "wifi_base"):
                found.append((lt, tf))
    require(found, "no world -> wifi_base transform on /tf")
    lt, tf = min(found, key=lambda x: x[0])
    require(lt <= round(scans[0]["t"] * 1e9), "the world -> wifi_base transform must be logged at or before the first scan")
    require((tf.translation.x, tf.translation.y, tf.translation.z) == (0, 0, 1) and quat_equal(tf.rotation, 0, 0, 0, 1),
            "world -> wifi_base should be translation (0, 0, 1) with no rotation")

main(check)
