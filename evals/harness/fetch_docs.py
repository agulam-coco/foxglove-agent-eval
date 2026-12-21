#!/usr/bin/env python3
"""Download the frozen Foxglove documentation an eval needs; it isn't stored in the repo.

  python3 evals/harness/fetch_docs.py [company]      # default: foxglove

For every arm under frozen_arms in the company's eval.json that has a source_url, rebuild the arm file
(our added first line, a one-line source header, then the page unedited). For every page listed there,
save it with its source header under the arm's docs folder. Each file is saved only if its sha256
matches the recorded one. Exits with an error naming every page that changed or couldn't be downloaded.
"""
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def header(url, fetched, extra=""):
    return f"<!-- Snapshot of {url} fetched {fetched}. Foxglove's own text, unedited below this line.{extra} -->\n\n"


def wanted(eval_dir, cfg):
    """(name, url, snapshot date, text to put before the page, expected sha256, destination) per file."""
    for arm, frozen in cfg.get("frozen_arms", {}).items():
        url = frozen.get("source_url")
        if url:
            day = frozen["source_fetched"]
            prefix = frozen["added_first_line"] + "\n\n" + header(url, day, f' Used as CLAUDE.md for the "{arm}" arm.')
            yield cfg["arms"][arm], url, day, prefix, frozen["sha256"], eval_dir / cfg["arms"][arm]
        for p in frozen.get("pages", []):
            src = cfg["arm_files"][arm]["src"]
            yield (f"{src}/{p['path']}", p["url"], p["fetched"], header(p["url"], p["fetched"]), p["sha256"],
                   eval_dir / src / p["path"])


def main():
    company = sys.argv[1] if len(sys.argv) > 1 else "foxglove"
    eval_dir = ROOT / "companies" / company / "eval"
    cfg = json.loads((eval_dir / "eval.json").read_text())
    changed, failed, saved, total = [], [], 0, 0
    for name, url, day, prefix, want, dest in wanted(eval_dir, cfg):
        total += 1
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "eval-docs-fetcher"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = resp.read()
        except OSError as e:
            failed.append(f"  {name}  ({url}): {e}")
            continue
        data = prefix.encode() + body
        if hashlib.sha256(data).hexdigest() != want:
            changed.append(f"  {name}  ({url}), snapshot of {day}")
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        saved += 1
    print(f"{saved} of {total} files downloaded and matching their recorded hashes")
    msg = []
    if changed:
        msg.append("STOPPED: these pages changed since the eval's snapshot and were not saved:\n" + "\n".join(changed))
    if failed:
        msg.append("STOPPED: these pages could not be downloaded:\n" + "\n".join(failed))
    if msg:
        sys.exit("\n".join(msg))


if __name__ == "__main__":
    main()
