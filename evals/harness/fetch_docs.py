#!/usr/bin/env python3
"""Download the frozen documentation pages an eval needs; they aren't stored in the repo.

  python3 evals/harness/fetch_docs.py [company]      # default: foxglove

For every page listed under frozen_arms in the company's eval.json: download its source URL, add the
same one-line header the eval used, check the sha256 against the recorded one, and save it under
arms/docs-pages/. Exits with an error naming every page that changed or couldn't be downloaded.
"""
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    company = sys.argv[1] if len(sys.argv) > 1 else "foxglove"
    eval_dir = ROOT / "companies" / company / "eval"
    cfg = json.loads((eval_dir / "eval.json").read_text())
    changed, failed, saved, total = [], [], 0, 0
    for arm, frozen in cfg.get("frozen_arms", {}).items():
        for page in frozen.get("pages", []):
            total += 1
            dest = eval_dir / cfg["arm_files"][arm]["src"] / page["path"]
            try:
                req = urllib.request.Request(page["url"], headers={"User-Agent": "eval-docs-fetcher"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    body = resp.read()
            except OSError as e:
                failed.append(f"  {page['path']}  ({page['url']}): {e}")
                continue
            header = (f"<!-- Snapshot of {page['url']} fetched {page['fetched']}. Foxglove's own text, "
                      "unedited below this line. -->\n\n")
            data = header.encode() + body
            if hashlib.sha256(data).hexdigest() != page["sha256"]:
                changed.append(f"  {page['path']}  ({page['url']}), snapshot of {page['fetched']}")
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            saved += 1
    print(f"{saved} of {total} pages downloaded and matching their recorded hashes")
    msg = []
    if changed:
        msg.append("STOPPED: these pages changed since the eval's snapshot and were not saved:\n" + "\n".join(changed))
    if failed:
        msg.append("STOPPED: these pages could not be downloaded:\n" + "\n".join(failed))
    if msg:
        sys.exit("\n".join(msg))


if __name__ == "__main__":
    main()
