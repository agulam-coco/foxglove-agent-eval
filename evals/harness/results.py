#!/usr/bin/env python3
"""Turn finished runs into companies/<slug>/eval/results.json. A separate, deliberate step: run.py never
writes results.json.

  python3 evals/harness/results.py foxglove --headline <workflows run dir> --also <basics run dir>

Every trial in the runs is counted; nothing is dropped. Trials excluded from pass rates (harness error,
checker crash, failed isolation check) are listed with their reason.

"Real difference" test, per arm against plain, paired by task: for each task, the arm's passes minus
plain's passes (and the per-task median differences in cost, time, turns). Exact two-sided sign test
across tasks, ties dropped. A difference is called real only if p < 0.05.
"""
import argparse
import json
import math
import re
import statistics
import sys
from collections import Counter
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import run  # noqa: E402

ALPHA = 0.05


def sign_test(diffs):
    d = [x for x in diffs if x is not None and x != 0]
    n, k = len(d), sum(1 for x in d if x > 0)
    if n == 0:
        return {"better_or_higher": 0, "worse_or_lower": 0, "ties": len(diffs), "p": 1.0}
    tail = sum(math.comb(n, i) for i in range(0, min(k, n - k) + 1)) / 2 ** n
    return {"better_or_higher": k, "worse_or_lower": n - k, "ties": len(diffs) - n, "p": round(min(1.0, 2 * tail), 4)}


def tier_block(trials, arms, tier, frozen):
    rs = [r for r in trials if r.get("tier") == tier]
    tasks = list(dict.fromkeys(r["task"] for r in rs))
    out = {"tasks": len(tasks), "trials": len(rs), "arms": {}, "vs_plain": {}, "per_task": {}}
    for a in arms:
        s = run.arm_stats([r for r in rs if r["arm"] == a])
        if tier == "basics" and a == "skill":
            s["label"] = "tuned on this tier"
        out["arms"][a] = s
    paired = run.paired(rs, tasks, arms)
    for a in arms:
        if a == "plain":
            continue
        pass_d = []
        for t in tasks:
            def rate(arm):
                v = [r for r in rs if r["task"] == t and r["arm"] == arm and not run.excluded(r)]
                return (sum(1 for r in v if r.get("pass")) / len(v)) if v else None
            pa, pp = rate(a), rate("plain")
            pass_d.append(None if pa is None or pp is None else pa - pp)
        block = {"pass_rate_diff_by_task": dict(zip(tasks, [None if x is None else round(x, 3) for x in pass_d])),
                 "pass_sign_test": sign_test(pass_d)}
        for m in ("cost", "time", "turns"):
            ds = [paired[t][a]["delta"][m] for t in tasks]
            block[f"median_{m}_diff"] = run.med(ds)
            block[f"{m}_sign_test"] = sign_test(ds)
        real = [k for k in ("pass", "cost", "time", "turns") if block[f"{k}_sign_test"]["p"] < ALPHA]
        block["real_difference"] = real
        if tier == "basics" and a == "skill":
            block["label"] = "tuned on this tier"
        out["vs_plain"][a] = block
    for t in tasks:
        row = {}
        for a in arms:
            tr = [r for r in rs if r["task"] == t and r["arm"] == a]
            row[a] = {"results": ["pass" if r.get("pass") else ("excluded" if run.excluded(r) else "fail") for r in tr],
                      "failures": [{"try": r["try"], "reason": r.get("reason"),
                                    "agent_status": r.get("agent_status")}
                                   for r in tr if not r.get("pass")],
                      "median_cost_usd": paired[t][a]["cost"], "median_wall_s": paired[t][a]["time"],
                      "median_turns": paired[t][a]["turns"]}
        out["per_task"][t] = row
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("company")
    ap.add_argument("--headline", required=True, help="workflows run dir")
    ap.add_argument("--also", action="append", default=[], help="other run dirs (basics)")
    ap.add_argument("--out", help="default companies/<slug>/eval/results.json")
    ap.add_argument("--failure-modes", help="JSON file: [{mode, pattern}] regexes over failure reasons")
    a = ap.parse_args()
    eval_dir, cfg, _ = run.load_company(a.company)
    runs = [json.loads((Path(d) / "summary.json").read_text()) for d in [a.headline, *a.also]]
    arms = runs[0]["arm_order"]
    trials = [r for s in runs for r in s["trials"]]

    fails = [r for r in trials if not r.get("pass") and not run.excluded(r)]
    modes = []
    if a.failure_modes:
        spec = json.loads(Path(a.failure_modes).read_text())
        counted = Counter()
        examples = {}
        for r in fails:
            for m in spec:
                if re.search(m["pattern"], r.get("reason") or "", re.I):
                    counted[m["mode"]] += 1
                    examples.setdefault(m["mode"], []).append(f"{r['task']}-{r['arm']}-{r['try']}")
                    break
            else:
                counted["other"] += 1
                examples.setdefault("other", []).append(f"{r['task']}-{r['arm']}-{r['try']}")
        modes = [{"mode": m, "count": n, "trials": examples[m]} for m, n in counted.most_common()]

    res = {
        "company": a.company,
        "question": cfg["question"],
        "written": date.today().isoformat(),
        "model": cfg["model"],
        "claude_code": runs[0].get("claude_cli"),
        "sdk": cfg["agent_requirements"],
        "agent_tools": cfg["agent_tools"],
        "arms": {k: {"file": cfg["arms"][k], "sha256": runs[0]["arm_sha256"].get(k),
                     "version": (cfg.get("frozen_arms") or {}).get(k, {}).get("version")} for k in arms},
        "runs": [{"label": s["label"], "dir": str(Path(d).resolve().relative_to(eval_dir)), "tier": s.get("tier"),
                  "tries": s["tries"], "started": s["started"], "finished": s["finished"],
                  "trials": len(s["trials"]), "cost_usd": s["total_cost_usd"],
                  "stopped_early": s.get("stopped_early")} for s, d in zip(runs, [a.headline, *a.also])],
        "total_cost_usd": round(sum(s["total_cost_usd"] for s in runs), 4),
        "caveats": run.CAVEATS + [
            "Basics-tier skill numbers are tuned on this tier (skill.md v1 was tuned on basics, then frozen before "
            "the workflows tier was written).",
            f"A difference is called real only if an exact sign test across tasks (paired with plain) gives p < {ALPHA}.",
            "Bash runs sandboxed with no web access, and no arm has WebFetch or WebSearch; the docs arm reads frozen "
            "local copies of the SDK pages linked from coding-agents.md.",
        ],
        "headline": {"tier": "workflows", **tier_block(trials, arms, "workflows", cfg.get("frozen_arms"))},
        "basics": tier_block(trials, arms, "basics", cfg.get("frozen_arms")),
        "failure_modes": modes,
        "excluded_trials": [{"trial": f"{r['task']}-{r['arm']}-{r['try']}", "why": run.excluded(r),
                             "reason": r.get("reason")} for r in trials if run.excluded(r)],
        "timeouts": [f"{r['task']}-{r['arm']}-{r['try']}" for r in trials if r.get("agent_status") == "timeout"],
    }
    out = Path(a.out) if a.out else eval_dir / "results.json"
    if out.exists():   # keep top-level keys this script doesn't write, such as "teleop"
        res.update({k: v for k, v in json.loads(out.read_text()).items() if k not in res})
    out.write_text(json.dumps(res, indent=2) + "\n")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
