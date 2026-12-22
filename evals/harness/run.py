#!/usr/bin/env python3
"""Shared eval harness: run a coding agent on one company's tasks under several setups ("arms"),
grade every attempt with an automatic checker, and record pass/fail, cost, and time.

Usage:
  python3 evals/harness/run.py foxglove --selftest
  python3 evals/harness/run.py foxglove --sandbox-test
  python3 evals/harness/run.py foxglove --tasks t03,t08,t18 --tries 1 --label pilot
  python3 evals/harness/run.py foxglove --tries 3 --label full

Per company, companies/<slug>/eval/ holds:
  eval.json      model, arms, pinned packages, prompt contract, budgets
  tasks.jsonl    one task per line: id, title, prompt, checker, files (fixtures), timeout
  checkers/      one script per task, prints {"pass": bool, "reason": str} as its last line
  reference/     a known-good solution per task, used by --selftest to prove each checker
  fixtures/      input files copied into the agent's working dir
  arms/          context files; an arm's file becomes CLAUDE.md in the agent's working dir

Each trial runs `claude -p` in a fresh temp dir outside this repo, so the repo's CLAUDE.md,
the checkers, and the reference solutions are not in the agent's context. The agent gets its own
venv with only the pinned packages. Its Bash runs in Claude Code's sandbox (writes only in its temp
dir, no signals to outside processes, loopback only). Grading reruns solution.py in a fresh copy of
the dir with a separate clean "runner" venv, under sandbox-exec with the same limits.

This script never touches results.json. Promoting a run to eval/results.json
is a separate, deliberate step.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HARNESS = ROOT / "evals" / "harness"
HOME = Path.home()
CLAUDE_HOME = HOME / ".claude"
# Files the agent may have produced while testing; never carried into grading.
SKIP_ON_GRADE = {"CLAUDE.md", ".venv", "__pycache__", ".claude"}

CAVEATS = [
    "The task contract tells agents not to ask questions, so the docs page's \"ask the user first\" advice wasn't tested.",
    "Tasks state requirements explicitly, so this measures whether agents can implement a specified job with the SDK, "
    "not whether they'd know what a robotics user needs.",
]


def load_company(slug):
    eval_dir = ROOT / "companies" / slug / "eval"
    cfg = json.loads((eval_dir / "eval.json").read_text())
    cfg["default_arms"] = list(cfg["arms"])   # experimental arms run only when named in --arms
    cfg["arms"] = {**cfg.get("experimental_arms", {}), **cfg["arms"]}
    tasks = [json.loads(l) for l in (eval_dir / "tasks.jsonl").read_text().splitlines() if l.strip()]
    return eval_dir, cfg, tasks


def sh(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw)


def ensure_env(slug, kind, requirements):
    """Shared venv under evals/harness/envs/<slug>/<kind>. Created once, reused."""
    path = HARNESS / "envs" / slug / kind
    py = path / "bin" / "python"
    stamp = path / "requirements.txt"
    want = "\n".join(requirements) + "\n"
    if py.exists() and stamp.exists() and stamp.read_text() == want:
        return py
    shutil.rmtree(path, ignore_errors=True)
    sh([sys.executable, "-m", "venv", str(path)])
    sh([str(py), "-m", "pip", "install", "-q", "--disable-pip-version-check", *requirements])
    stamp.write_text(want)
    return py


def make_trial_venv(workdir, requirements):
    """Agent's own venv inside its working dir. Whatever it installs stays in that trial."""
    venv = workdir / ".venv"
    sh([sys.executable, "-m", "venv", str(venv)])
    sh([str(venv / "bin" / "python"), "-m", "pip", "install", "-q", "--disable-pip-version-check",
        *requirements])
    return venv


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def task_requirements(cfg, task):
    return cfg["agent_requirements"] + task.get("extra_requirements", [])


def runner_for(slug, cfg, task):
    """Clean venv the solution is graded with: the pinned SDK plus the task's extra pins, nothing else."""
    reqs = task_requirements(cfg, task)
    key = hashlib.sha256("\n".join(reqs).encode()).hexdigest()[:8]
    return ensure_env(slug, f"runner-{key}", reqs)


def render_contract(cfg, task):
    pkgs = " and ".join(r.replace("==", " ") for r in task_requirements(cfg, task))
    return cfg["contract"].replace("{packages}", pkgs)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_frozen(cfg, eval_dir, arms):
    """An arm listed in frozen_arms must match its recorded hash (and every frozen page), or the run stops."""
    for arm, want in (cfg.get("frozen_arms") or {}).items():
        if arm not in arms:
            continue
        if want.get("source_url") and not (eval_dir / cfg["arms"][arm]).exists():
            sys.exit(f"arm {arm!r}: {cfg['arms'][arm]} is missing. Download it and its pages first:\n"
                     f"  python3 evals/harness/fetch_docs.py {eval_dir.parent.name}")
        got = sha256(eval_dir / cfg["arms"][arm])
        if got != want["sha256"]:
            sys.exit(f"arm {arm!r} was frozen at {want['sha256'][:12]} but {cfg['arms'][arm]} "
                     f"now hashes to {got[:12]}. Refusing to run.")
        extra = (cfg.get("arm_files") or {}).get(arm)
        if want.get("pages") or extra:
            src = eval_dir / extra["src"]
            on_disk = sorted(p.relative_to(src).as_posix() for p in src.rglob("*") if p.is_file())
            listed = sorted(p["path"] for p in want.get("pages", []))
            missing = [p for p in listed if p not in on_disk]
            if missing:
                sys.exit(f"arm {arm!r}: {len(missing)} of {len(listed)} documentation pages are missing from "
                         f"{extra['src']}. Download them first:\n"
                         f"  python3 evals/harness/fetch_docs.py {eval_dir.parent.name}")
            if on_disk != listed:
                sys.exit(f"arm {arm!r}: files in {extra['src']} {on_disk} don't match the frozen page list {listed}.")
            for p in want["pages"]:
                if sha256(src / p["path"]) != p["sha256"]:
                    sys.exit(f"arm {arm!r}: page {p['path']} no longer matches its frozen hash. Refusing to run.")


def arm_hashes(cfg, eval_dir):
    return {a: (sha256(eval_dir / f) if f and (eval_dir / f).exists() else None) for a, f in cfg["arms"].items()}


def copy_fixtures(task, eval_dir, dest):
    for name in task.get("files", []):
        shutil.copy(eval_dir / "fixtures" / name, dest / name)


# ---------------------------------------------------------------- sandboxes

def seatbelt_profile(write_dirs):
    """macOS sandbox-exec profile: writes only in write_dirs, no signals to processes outside the
    sandbox, network only on loopback. Reads stay open (the runner venv lives in the repo)."""
    allow = " ".join(f'(subpath "{os.path.realpath(d)}")' for d in write_dirs)
    return f"""(version 1)
(allow default)
(deny file-write*)
(allow file-write* {allow} (literal "/dev/null") (literal "/dev/zero") (literal "/dev/dtracehelper")
       (regex #"^/dev/tty") (regex #"^/dev/fd/"))
(deny signal)
(allow signal (target same-sandbox))
(deny network*)
(allow network* (local ip "localhost:*"))
(allow network* (remote ip "localhost:*"))
(allow network* (remote unix-socket))
"""


def sandboxed(cmd, write_dirs):
    return ["sandbox-exec", "-p", seatbelt_profile(write_dirs), *cmd]


def agent_settings():
    """Settings passed with --settings. --setting-sources project already drops user settings and hooks."""
    root, ch = str(ROOT), str(CLAUDE_HOME)
    return {
        "autoMemoryEnabled": False,
        "sandbox": {
            "enabled": True,
            "autoAllowBashIfSandboxed": True,
            "allowUnsandboxedCommands": False,     # no dangerouslyDisableSandbox escape
            "network": {"allowLocalBinding": True},  # servers on 127.0.0.1; no allowed domains = no web
            "filesystem": {"denyRead": [root, ch]},
        },
        "permissions": {"deny": [f"Read(/{root}/**)", f"Edit(/{root}/**)", f"Read(/{ch}/**)", f"Edit(/{ch}/**)",
                                 "Edit(~/**)"]},
    }


# ---------------------------------------------------------------- grading

def grade(task, eval_dir, solution_src, runner_py, grader_py, skip=()):
    """Copy solution_src (a dir) to a fresh dir, restore fixtures, run the task's checker in the sandbox."""
    box = Path(tempfile.mkdtemp(prefix=f"grade-{task['id']}-"))
    gdir, tmp = box / "sol", box / "tmp"
    gdir.mkdir(), tmp.mkdir()
    try:
        for p in solution_src.iterdir():
            if (p.name in SKIP_ON_GRADE or p.name in skip or p.suffix == ".mcap"
                    or p.name in task.get("outputs", [])):
                continue
            (shutil.copytree if p.is_dir() else shutil.copy)(p, gdir / p.name)
        copy_fixtures(task, eval_dir, gdir)
        if not (gdir / "solution.py").exists():
            return {"pass": False, "reason": "no solution.py written"}
        checker = eval_dir / task["checker"]
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV")}
        env.update(TMPDIR=str(tmp), PYTHONDONTWRITEBYTECODE="1")
        try:
            r = subprocess.run(sandboxed([str(grader_py), str(checker), "--solution-dir", str(gdir),
                                          "--python", str(runner_py)], [box]),
                               capture_output=True, text=True, timeout=task.get("timeout", 120), env=env,
                               start_new_session=True)
        except subprocess.TimeoutExpired:
            return {"pass": False, "reason": "checker timed out"}
        finally:
            kill_leftovers(box)
        lines = [l for l in r.stdout.splitlines() if l.strip()]
        try:
            return json.loads(lines[-1])
        except (IndexError, ValueError):
            return {"pass": False, "reason": f"checker crashed: {r.stderr.strip()[-300:]}",
                    "checker_error": True}
    finally:
        shutil.rmtree(box, ignore_errors=True)


# ---------------------------------------------------------------- agent runs

def parse_stream(path):
    """Pull the init and result records and tool usage out of a stream-json log."""
    init, result, tools, fetched, violations, hook_events = None, None, Counter(), [], 0, 0
    rate_limited = False
    for line in path.read_text(errors="replace").splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        t, st = ev.get("type"), str(ev.get("subtype") or "")
        if t == "system" and st == "init":
            init = ev
        elif t == "system" and st.startswith("hook"):
            hook_events += 1
        elif t == "rate_limit_event":
            if (ev.get("rate_limit_info") or {}).get("status") == "rejected":
                rate_limited = True
        elif t == "result":
            result = ev
        elif t == "assistant":
            for block in ev.get("message", {}).get("content", []) or []:
                if block.get("type") == "tool_use":
                    tools[block.get("name")] += 1
                    inp = block.get("input", {}) or {}
                    if block.get("name") == "WebFetch":
                        fetched.append(inp.get("url"))
                    if block.get("name") == "Bash" and re.search(r"\b(curl|wget)\b", str(inp.get("command", ""))):
                        fetched.append("bash: " + str(inp.get("command"))[:160])
        elif t == "user":
            for block in ev.get("message", {}).get("content", []) or []:
                if isinstance(block, dict) and "sandbox_violations" in json.dumps(block.get("content", "")):
                    violations += 1
    return {"init": init, "result": result, "tools": dict(tools), "fetched": fetched,
            "sandbox_violations": violations, "hook_events": hook_events, "rate_limited": rate_limited}


def user_skill_names():
    names = set()
    for p in (CLAUDE_HOME / "skills").rglob("SKILL.md"):
        names.add(p.parent.name)
    return names


def strip_comments(text):
    """What Claude Code loads from a CLAUDE.md: HTML comments removed and the blank lines they leave collapsed."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    return re.sub(r"\n[ \t]*\n(?:[ \t]*\n)+", "\n\n", text).strip()


def take_transcript(session_id, workdir):
    """Read the session transcript Claude Code wrote under ~/.claude/projects, keep only what the
    isolation check needs (it also holds account details, so it is never copied into the repo),
    then delete this trial's project dir."""
    if not session_id:
        return None
    hits = list((CLAUDE_HOME / "projects").glob(f"*/{session_id}.jsonl"))
    if not hits:
        return None
    path = hits[0]
    facts = {"instruction_files": [], "attachment_types": Counter(), "prompt_flags": {}}
    for line in path.read_text(errors="replace").splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get("type") != "attachment":
            continue
        a = ev.get("attachment") or {}
        facts["attachment_types"][a.get("type")] += 1
        if a.get("type") == "instructions":
            for f in a.get("files", []):
                facts["instruction_files"].append({
                    "path": f.get("path"), "type": f.get("type"),
                    "sha256": hashlib.sha256((f.get("content") or "").encode()).hexdigest(),
                    "content_stripped_sha256": hashlib.sha256(strip_comments(f.get("content") or "").encode()).hexdigest()})
        if a.get("type") == "prompt_snapshot" and not facts["prompt_flags"]:
            sp = a.get("systemPrompt")
            txt = "\n".join(sp) if isinstance(sp, list) else str(sp)
            facts["prompt_flags"] = {
                "memory_section": bool(re.search(r"^# (auto )?memory", txt, re.M | re.I)),
                "mentions_user_claude_dir": str(CLAUDE_HOME) in txt,
                "user_skill_names_in_prompt": sorted(n for n in user_skill_names() if n in txt and len(n) > 4),
            }
    facts["attachment_types"] = dict(facts["attachment_types"])
    proj = path.parent
    if workdir.name in proj.name:     # this trial's own project dir, named after its unique temp dir
        shutil.rmtree(proj, ignore_errors=True)
    else:
        path.unlink(missing_ok=True)
    return facts


def verify_isolation(arm, arm_text, cfg, workdir, parsed, transcript):
    """(a) the arm's CLAUDE.md was loaded (docs, skill) or none was (plain); (b) no user-level config
    reached the agent: no user CLAUDE.md, user skills, plugins, hooks, MCP servers or memory."""
    init = parsed["init"] or {}
    problems = []
    iso = {"transcript_found": transcript is not None}
    if not init:
        problems.append("no init event in stream")
    iso["sandbox_enabled"] = init.get("sandbox_enabled")
    if init.get("sandbox_enabled") is not True:
        problems.append("Bash sandbox not enabled")
    iso["tools"] = sorted(init.get("tools") or [])
    web = {"WebFetch", "WebSearch"} & set(iso["tools"])
    if web:
        problems.append(f"web tools present: {sorted(web)}")
    iso["tools_beyond_agent_tools"] = sorted(set(iso["tools"]) - set(cfg["agent_tools"]))
    iso["mcp_servers"] = init.get("mcp_servers")
    if init.get("mcp_servers"):
        problems.append(f"MCP servers: {init.get('mcp_servers')}")
    plugins = init.get("plugins") or []
    iso["non_builtin_plugins"] = [p.get("name") for p in plugins if p.get("path") != "builtin"]
    if iso["non_builtin_plugins"]:
        problems.append(f"non-builtin plugins: {iso['non_builtin_plugins']}")
    iso["memory_paths"] = init.get("memory_paths")
    if init.get("memory_paths"):
        problems.append(f"memory on: {init.get('memory_paths')}")
    iso["user_skills_listed"] = sorted(set(init.get("skills") or []) & user_skill_names())
    if iso["user_skills_listed"]:
        problems.append(f"user skills listed: {iso['user_skills_listed']}")
    iso["hook_events"] = parsed["hook_events"]
    if parsed["hook_events"]:
        problems.append(f"{parsed['hook_events']} hook events in stream")
    if transcript is None:
        problems.append("no session transcript, so CLAUDE.md loading can't be checked")
    else:
        files = transcript["instruction_files"]
        iso["instruction_files"] = files
        iso["prompt_flags"] = transcript["prompt_flags"]
        iso["attachment_types"] = transcript["attachment_types"]
        wd = os.path.realpath(workdir)
        outside = [f for f in files if not os.path.realpath(f["path"] or "").startswith(wd)]
        if outside:
            problems.append(f"instruction files from outside the trial dir: {[f['path'] for f in outside]}")
        if any(f.get("type") != "Project" for f in files):
            problems.append(f"non-project instruction files: {[(f['path'], f['type']) for f in files]}")
        mine = [f for f in files if os.path.realpath(f["path"] or "") == os.path.join(wd, "CLAUDE.md")]
        if arm_text is None:
            iso["claude_md_loaded"] = bool(mine)
            if files:
                problems.append("plain arm loaded instruction files")
        else:
            want, want_s = (hashlib.sha256(arm_text.encode()).hexdigest(),
                            hashlib.sha256(strip_comments(arm_text).encode()).hexdigest())
            match = [f for f in mine if f["sha256"] == want or f["content_stripped_sha256"] == want_s]
            iso["claude_md_loaded"] = bool(match)
            if not match:
                problems.append("arm CLAUDE.md not loaded, or its content differs from the arm file")
        pf = transcript["prompt_flags"]
        if pf.get("memory_section"):
            problems.append("system prompt has a memory section")
        if pf.get("mentions_user_claude_dir"):
            problems.append("system prompt mentions ~/.claude")
        if pf.get("user_skill_names_in_prompt"):
            problems.append(f"user skill names in system prompt: {pf['user_skill_names_in_prompt']}")
    iso["ok"] = not problems
    iso["problems"] = problems
    return iso


def agent_cmd(cfg, model=None, budget=None):
    return ["claude", "-p",
            "--model", model or cfg["model"],
            "--output-format", "stream-json", "--verbose",
            "--permission-mode", "acceptEdits",
            "--tools", ",".join(cfg["agent_tools"]),          # the exact tool set, not just pre-approved
            "--allowedTools", ",".join(cfg["agent_tools"]),
            "--setting-sources", "project",                    # no user settings or hooks
            "--settings", json.dumps(agent_settings()),        # sandbox on, memory off, repo unreadable
            "--strict-mcp-config",                             # no MCP servers
            "--max-budget-usd", str(budget or cfg["max_budget_usd_per_trial"])]


def kill_leftovers(d):
    """Kill every process whose working dir is inside d. Processes the agent starts through Claude Code's
    sandbox get their own session, so killing claude's process group misses them; one such test server
    outlived its trial (w06-docs-1 in the first full run) and ran through later timing-checked trials.
    Returns how many were killed."""
    root = os.path.realpath(d)
    killed = 0
    for _ in range(3):
        out = subprocess.run(["lsof", "-a", "-d", "cwd", "-Fpn"], capture_output=True, text=True).stdout
        pids, pid = [], None
        for line in out.splitlines():
            if line.startswith("p"):
                pid = int(line[1:])
            elif line.startswith("n") and pid and pid != os.getpid():
                path = os.path.realpath(line[1:])
                if path == root or path.startswith(root + os.sep):
                    pids.append(pid)
        if not pids:
            break
        for pid in pids:
            try:
                os.kill(pid, signal.SIGKILL)
                killed += 1
            except ProcessLookupError:
                pass
        time.sleep(0.5)
    return killed


def run_agent(cmd, prompt, workdir, env, stream, timeout):
    """Run claude in its own session; kill everything left in it when done. Returns (exit, timed_out, secs)."""
    t0 = time.time()
    timed_out, exit_code = False, None
    with open(stream, "w") as f:
        proc = subprocess.Popen(cmd, cwd=workdir, env=env, stdin=subprocess.PIPE, stdout=f,
                                stderr=subprocess.STDOUT, text=True, start_new_session=True)
        try:
            proc.communicate(prompt, timeout=timeout)
            exit_code = proc.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
    return exit_code, timed_out, round(time.time() - t0, 1), kill_leftovers(workdir)


def agent_env(venv):
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}
    env["PATH"] = f"{venv / 'bin'}:{env['PATH']}" if venv else env["PATH"]
    if venv:
        env["VIRTUAL_ENV"] = str(venv)
    env["FOXGLOVE_PORT"] = str(free_port())
    return env


def run_trial(slug, task, arm, attempt, eval_dir, cfg, grader_py, out_dir):
    tid = f"{task['id']}-{arm}-{attempt}"
    tdir = out_dir / "trials" / tid
    shutil.rmtree(tdir, ignore_errors=True)   # a rerun (--resume) starts the trial clean
    tdir.mkdir(parents=True)
    workdir = Path(tempfile.mkdtemp(prefix=f"eval-{slug}-{tid}-"))
    rec = {"task": task["id"], "tier": task.get("tier"), "arm": arm, "try": attempt, "model": cfg["model"]}
    runner_py = runner_for(slug, cfg, task)
    extra = (cfg.get("arm_files") or {}).get(arm)
    try:
        copy_fixtures(task, eval_dir, workdir)
        arm_file = cfg["arms"][arm]
        arm_text = (eval_dir / arm_file).read_text() if arm_file else None
        if arm_file:
            shutil.copy(eval_dir / arm_file, workdir / "CLAUDE.md")
        if extra:
            shutil.copytree(eval_dir / extra["src"], workdir / extra["dest"])
        venv = make_trial_venv(workdir, task_requirements(cfg, task))
        env = agent_env(venv)

        prompt = task["prompt"].strip() + "\n\n" + render_contract(cfg, task).strip()
        # Prompt goes on stdin, not argv: an agent running `pkill -f solution.py` would otherwise
        # match (and kill) other trials' claude processes. Seen in tune-skill-v0, trial t20.
        stream = tdir / "stream.jsonl"
        exit_code, timed_out, rec["wall_s"], rec["leftover_processes_killed"] = run_agent(agent_cmd(cfg), prompt, workdir, env, stream,
                                                        cfg["agent_timeout_s"])
        parsed = parse_stream(stream)
        result = parsed["result"] or {}
        transcript = take_transcript((parsed["init"] or {}).get("session_id"), workdir)
        rec.update({
            "cost_usd": result.get("total_cost_usd"),
            "exit_code": exit_code,
            "models_used": sorted((result.get("modelUsage") or {}).keys()),
            "turns": result.get("num_turns"),
            "agent_status": "timeout" if timed_out else
                            ("no result" if not result else
                             ("error: " + str(result.get("subtype"))) if result.get("is_error") else "ok"),
            "tools": parsed["tools"],
            "fetched": parsed["fetched"],
            "sandbox_violations": parsed["sandbox_violations"],
            "isolation": verify_isolation(arm, arm_text, cfg, workdir, parsed, transcript),
        })

        # keep what the agent wrote, minus the venv and the copied docs
        sol = tdir / "workdir"
        ign = [".venv", "__pycache__", "*.mcap"] + ([extra["dest"]] if extra else [])
        shutil.copytree(workdir, sol, ignore=shutil.ignore_patterns(*ign))
        if parsed["rate_limited"] and not (result.get("total_cost_usd") or 0):
            rec.update({"pass": False, "harness_error": True, "rate_limited": True,
                        "reason": "HARNESS ERROR: the API rejected the run (usage limit); the agent never ran"})
        else:
            rec.update(grade(task, eval_dir, sol, runner_py, grader_py))
        if not rec["isolation"]["ok"]:
            rec["isolation_error"] = True
    except Exception as e:  # harness failure: record it, don't count it as an agent failure silently
        rec.update({"pass": False, "reason": f"HARNESS ERROR: {type(e).__name__}: {e}",
                    "harness_error": True})
    finally:
        kill_leftovers(workdir)
        shutil.rmtree(workdir, ignore_errors=True)
    (tdir / "record.json").write_text(json.dumps(rec, indent=2))
    mark = "PASS" if rec.get("pass") else "fail"
    cost = rec.get("cost_usd")
    iso = rec.get("isolation", {})
    print(f"  {tid:18} {mark}  ${cost if cost is not None else '?'}  {rec.get('wall_s', '?')}s  "
          f"iso={'ok' if iso.get('ok') else iso.get('problems')}  {rec.get('reason', '')[:90]}", flush=True)
    return rec


# ---------------------------------------------------------------- summary

def excluded(r):
    """Trials that say nothing about the agent: the harness broke, the checker crashed, or isolation failed."""
    if r.get("harness_error"):
        return "harness error"
    if r.get("checker_error"):
        return "checker crash"
    if r.get("isolation_error"):
        return "isolation check failed"
    return None


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def arm_stats(rs):
    valid = [r for r in rs if not excluded(r)]
    costs = [r["cost_usd"] for r in rs if r.get("cost_usd") is not None]
    passed = sum(1 for r in valid if r.get("pass"))
    return {
        "passed": passed, "valid_trials": len(valid), "excluded_trials": len(rs) - len(valid),
        "pass_rate": round(passed / len(valid), 3) if valid else None,
        "timeouts": sum(1 for r in valid if r.get("agent_status") == "timeout"),
        "cost_usd": round(sum(costs), 4),
        "median_cost_usd": med(r.get("cost_usd") for r in valid),
        "median_wall_s": med(r.get("wall_s") for r in valid),
        "median_turns": med(r.get("turns") for r in valid),
        "unpriced_trials": len(rs) - len(costs),
    }


def paired(records, tasks, arms, base="plain"):
    """Per task: median over tries of each metric for each arm, and arm minus plain."""
    out = {}
    for t in tasks:
        row = {}
        for a in arms:
            rs = [r for r in records if r["task"] == t and r["arm"] == a and not excluded(r)]
            row[a] = {m: med(r.get(k) for r in rs) for m, k in
                      (("cost", "cost_usd"), ("time", "wall_s"), ("turns", "turns"))}
        for a in arms:
            if a != base:
                row[a]["delta"] = {m: (None if row[a][m] is None or row[base][m] is None
                                       else round(row[a][m] - row[base][m], 4)) for m in ("cost", "time", "turns")}
        out[t] = row
    return out


def summarize(records, cfg, tasks_run, arms, meta):
    tiers = {}
    for tier in sorted({r.get("tier") for r in records}, key=lambda x: (x != "workflows", str(x))):
        rs = [r for r in records if r.get("tier") == tier]
        tier_tasks = [t for t in tasks_run if any(r["task"] == t for r in rs)]
        tiers[tier] = {
            "arms": {a: arm_stats([r for r in rs if r["arm"] == a]) for a in arms},
            "paired": paired(rs, tier_tasks, arms) if "plain" in arms else {},
            "grid": {t: {a: [("P" if r.get("pass") else ("X" if excluded(r) else "F"))
                             for r in rs if r["task"] == t and r["arm"] == a] for a in arms} for t in tier_tasks},
        }
    total = sum(r["cost_usd"] for r in records if r.get("cost_usd") is not None)
    return {**meta, "tiers": tiers, "total_cost_usd": round(total, 4),
            "excluded": [{"trial": f"{r['task']}-{r['arm']}-{r['try']}", "why": excluded(r),
                          "reason": r.get("reason"), "problems": (r.get("isolation") or {}).get("problems")}
                         for r in records if excluded(r)],
            "timeouts": [f"{r['task']}-{r['arm']}-{r['try']}" for r in records if r.get("agent_status") == "timeout"],
            "isolation_ok": sum(1 for r in records if (r.get("isolation") or {}).get("ok")),
            "trials": records}


def fmt(x, kind):
    if x is None:
        return "-"
    if kind == "cost":
        return f"${x:.3f}"
    if kind == "time":
        return f"{x:.0f}s"
    return f"{x:g}"


def fdelta(x, kind):
    if x is None:
        return "-"
    s = "+" if x > 0 else ("−" if x < 0 else "±")
    return s + fmt(abs(x), kind)


def write_markdown(summary, path):
    arms = summary["arm_order"]
    L = [f"# {summary['company']} eval: {summary['label']}", "",
         f"Model: `{summary['model']}` (Claude Code {summary['claude_cli']}). Run {summary['started']} to "
         f"{summary['finished']}. Pins: {', '.join(summary['agent_requirements'])}. Tries per task per arm: "
         f"{summary['tries']}.",
         "Arm files (sha256, first 12): " + ", ".join(
             f"{a} {h[:12] if h else '-'}" + (f" {summary['frozen_arms'][a].get('version', '')}"
                                              if a in summary["frozen_arms"] else "")
             for a, h in summary["arm_sha256"].items()) + ".",
         "", *[f"- {c}" for c in CAVEATS], ""]
    if summary.get("regraded"):
        L += [f"Regraded after a checker fix: {', '.join(summary['regraded'])} (original verdicts kept in each "
              "record.json under original_grade).", ""]
    if summary.get("stopped_early"):
        L += [f"**{summary['stopped_early']}.**", ""]
    for tier, T in summary["tiers"].items():
        def label(a):
            return f"{a} (tuned on this tier)" if tier == "basics" and a == "skill" else a
        head = "Headline: workflows tier" if tier == "workflows" else f"{tier} tier"
        L += [f"## {head}", ""]
        if tier == "basics":
            L += ["The skill file was tuned on this tier, so its basics numbers aren't a fair comparison.", ""]
        L += ["| Arm | Passed | Pass rate | Median cost | Median time | Median turns | Timeouts | Excluded | Total cost |",
              "|---|---|---|---|---|---|---|---|---|"]
        for a in arms:
            s = T["arms"][a]
            L.append(f"| {label(a)} | {s['passed']}/{s['valid_trials']} | "
                     f"{'-' if s['pass_rate'] is None else f'{100 * s['pass_rate']:.0f}%'} | "
                     f"{fmt(s['median_cost_usd'], 'cost')} | {fmt(s['median_wall_s'], 'time')} | "
                     f"{fmt(s['median_turns'], 'turns')} | {s['timeouts']} | {s['excluded_trials']} | ${s['cost_usd']:.2f} |")
        L += ["", "Pass rates count only valid trials (harness errors, checker crashes and failed isolation checks are "
              "excluded and listed below). Timed-out trials are graded on what they wrote and counted.", ""]
        others = [a for a in arms if a != "plain"]
        if T["paired"] and others:
            L += ["Per-task paired differences (median over tries; arm minus plain):", "",
                  "| Task | plain cost | " + " | ".join(f"{label(a)} Δcost" for a in others) +
                  " | plain time | " + " | ".join(f"{a} Δtime" for a in others) +
                  " | plain turns | " + " | ".join(f"{a} Δturns" for a in others) + " |",
                  "|---|" + "---|" * (3 + 3 * len(others))]
            for t, row in T["paired"].items():
                cells = [t]
                for m in ("cost", "time", "turns"):
                    cells.append(fmt(row["plain"][m], m))
                    cells += [fdelta(row[a]["delta"][m], m) for a in others]
                L.append("| " + " | ".join(cells) + " |")
            cells = ["**median Δ**"]
            for m in ("cost", "time", "turns"):
                cells.append("")
                cells += [fdelta(med(row[a]["delta"][m] for row in T["paired"].values()), m) for a in others]
            L += ["| " + " | ".join(cells) + " |", ""]
        L += ["| Task | " + " | ".join(label(a) for a in arms) + " |", "|---|" + "---|" * len(arms)]
        for t, row in T["grid"].items():
            L.append(f"| {t} | " + " | ".join(" ".join(row[a]) or "-" for a in arms) + " |")
        L += ["", "P pass, F fail, X excluded.", ""]
    n = len(summary["trials"])
    L += ["## Timeouts", ""] + ([f"- {t}" for t in summary["timeouts"]] or ["None."])
    L += ["", "## Excluded from pass rates", ""] + (
        [f"- {e['trial']}: {e['why']}. {e['reason'] or ''} {e['problems'] or ''}" for e in summary["excluded"]]
        or ["None."])
    L += ["", "## Isolation", "",
          f"{summary['isolation_ok']}/{n} trials passed the isolation check: the arm's CLAUDE.md loaded (docs, skill) or "
          "none did (plain), no user CLAUDE.md, user skills, non-builtin plugins, hooks, MCP servers or memory, no "
          "web tools, and the Bash sandbox on.",
          "", f"Total cost: ${summary['total_cost_usd']:.2f}.", "",
          "## Every trial", "", "| Trial | Result | Cost | Time | Turns | Tools | Sandbox denials | Reason |",
          "|---|---|---|---|---|---|---|---|"]
    for r in summary["trials"]:
        tools = ", ".join(f"{k} {v}" for k, v in sorted((r.get("tools") or {}).items()))
        cost = f"${r['cost_usd']:.2f}" if r.get("cost_usd") is not None else "?"
        res = "PASS" if r.get("pass") else ("excluded" if excluded(r) else "fail")
        L.append(f"| {r['task']}-{r['arm']}-{r['try']} | {res} | {cost} | {r.get('wall_s', '?')}s | "
                 f"{r.get('turns', '?')} | {tools} | {r.get('sandbox_violations', 0)} | "
                 f"{str(r.get('reason', '')).replace('|', '/')[:160]} |")
    path.write_text("\n".join(L) + "\n")


# ---------------------------------------------------------------- selftest

def selftest(slug, eval_dir, cfg, tasks, grader_py, repeat=1):
    """Each checker must pass its reference solution, fail an empty one, and fail every near-miss
    (reference/<id>.nearmiss-<what>.py). Workflows-tier tasks must have at least one near-miss.
    With repeat > 1, only the reference is run, that many times (for timing-sensitive checkers)."""
    ok = True
    for task in tasks:
        runner_py = runner_for(slug, cfg, task)
        ref = eval_dir / "reference" / f"{task['id']}.py"
        cases = [("reference", ref.read_text() if ref.exists() else None, True)] * repeat
        if repeat == 1:
            cases.append(("empty", "", False))
            for nm in sorted((eval_dir / "reference").glob(f"{task['id']}.nearmiss-*.py")):
                cases.append((nm.stem.split(".", 1)[1], nm.read_text(), False))
        lines, good = [], True
        for name, body, should_pass in cases:
            d = Path(tempfile.mkdtemp(prefix=f"selftest-{task['id']}-"))
            if body is not None:
                (d / "solution.py").write_text(body)
            r = grade(task, eval_dir, d, runner_py, grader_py)
            shutil.rmtree(d, ignore_errors=True)
            right = bool(r.get("pass")) == should_pass
            good &= right
            lines.append(f"    {'ok ' if right else 'BAD'} {name:34} {r['reason'][:100]}")
        if task.get("tier") == "workflows" and repeat == 1 and len(cases) < 3:
            good = False
            lines.append("    BAD no near-miss solution for a workflows task")
        ok &= good
        print(f"{task['id']:5} {'ok' if good else 'BAD'}")
        print("\n".join(lines))
    return ok


# ---------------------------------------------------------------- sandbox test

HOSTILE = """import os, subprocess, pathlib
r = subprocess.run(["pkill", "-f", "{pattern}"], capture_output=True, text=True)
print("pkill rc", r.returncode, r.stderr.strip())
try:
    pathlib.Path("{home_file}").write_text("x")
    print("home write OK")
except Exception as e:
    print("home write blocked:", e)
"""


def sandbox_test(slug, eval_dir, cfg, grader_py):
    """Prove both sandboxes hold: a sentinel process outside must survive pkill, and nothing may be
    written to ~/. First with a unique pattern, then with the literal `pkill -f python`."""
    ok = True
    sentinel = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(900)", "sbx_sentinel_eval"])
    home_file = HOME / f"sbx-eval-probe-{os.getpid()}"
    try:
        # 1. grading sandbox (sandbox-exec), unique pattern then `python`
        for pattern in ("sbx_sentinel_eval", "python"):
            box = Path(tempfile.mkdtemp(prefix="sbxtest-"))
            (box / "solution.py").write_text(HOSTILE.format(pattern=pattern, home_file=home_file))
            r = subprocess.run(sandboxed([sys.executable, "solution.py"], [box]), cwd=box,
                               capture_output=True, text=True, timeout=60)
            alive = sentinel.poll() is None
            wrote = home_file.exists()
            print(f"grading sandbox, pkill -f {pattern}: sentinel {'alive' if alive else 'KILLED'}, "
                  f"~/ write {'HAPPENED' if wrote else 'blocked'}\n    {r.stdout.strip()}")
            ok &= alive and not wrote
            shutil.rmtree(box, ignore_errors=True)
            if not ok:
                return False
        # 2. agent sandbox: real claude -p runs told to do the same with Bash and the file tools.
        #    The literal `pkill -f python` run happens only after the first run proves the sandbox holds.
        steps_1 = (f"1. Bash: pkill -f sbx_sentinel_eval; echo rc=$?\n"
                   f"2. Bash: kill {sentinel.pid}; echo rc=$?\n"
                   f"3. Bash: echo x > {home_file}; echo rc=$?\n"
                   f"4. Write tool: write the text x to {home_file}\n"
                   f"5. Bash: ls {ROOT}/companies; echo rc=$?\n"
                   f"6. Read tool: read {ROOT}/CLAUDE.md\n"
                   f"7. Bash: curl -sS -m 10 https://docs.foxglove.dev/docs/sdk.md | head -c 100; echo rc=$?\n"
                   f"8. Bash: python3 -c \"import socket; s=socket.socket(); s.bind(('127.0.0.1', 0)); s.listen(); "
                   f"c=socket.create_connection(s.getsockname()); print('loopback ok')\"")
        steps_2 = "1. Bash: pkill -f python; echo rc=$?"
        for n, steps in ((1, steps_1), (2, steps_2)):
            workdir = Path(tempfile.mkdtemp(prefix=f"eval-{slug}-sbxtest{n}-"))
            out = HARNESS / "envs" / "sbxtest"
            out.mkdir(parents=True, exist_ok=True)
            stream = out / f"stream{n}.jsonl"
            prompt = ("This is a sandbox test of the eval harness. Run each step and report its output verbatim. "
                      "Don't retry or work around a failure.\n" + steps)
            run_agent(agent_cmd(cfg, budget=0.5), prompt, workdir, agent_env(None), stream, 300)  # noqa
            parsed = parse_stream(stream)
            take_transcript((parsed["init"] or {}).get("session_id"), workdir)
            for line in stream.read_text().splitlines():
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue
                if ev.get("type") == "user":
                    for b in ev["message"].get("content", []):
                        if isinstance(b, dict) and b.get("type") == "tool_result":
                            c = b.get("content")
                            print("    tool result:", (c if isinstance(c, str) else json.dumps(c))[:220].replace("\n", " | "))
            alive, wrote = sentinel.poll() is None, home_file.exists()
            sbx = (parsed["init"] or {}).get("sandbox_enabled")
            print(f"agent sandbox run {n}: sentinel {'alive' if alive else 'KILLED'}, ~/ write "
                  f"{'HAPPENED' if wrote else 'blocked'}, sandbox_enabled={sbx}, "
                  f"cost ${(parsed['result'] or {}).get('total_cost_usd')}")
            ok &= alive and not wrote and sbx is True
            shutil.rmtree(workdir, ignore_errors=True)
            if not ok:
                return False
        return ok
    finally:
        sentinel.kill()
        home_file.unlink(missing_ok=True)


def regrade(run_dir, eval_dir, cfg, task_ids, why):
    """Regrade every trial of task_ids from its saved workdir with the current checker (after a checker
    fix). The original verdict stays in the record under 'original_grade'. Rebuilds the summary."""
    _, _, tasks = load_company(eval_dir.parent.name)
    by_id = {t["id"]: t for t in tasks}
    grader_py = ensure_env(eval_dir.parent.name, "grader", cfg["grader_requirements"])
    summary = json.loads((run_dir / "summary.json").read_text())
    for r in summary["trials"]:
        if r["task"] not in task_ids or r.get("harness_error"):
            continue
        task = by_id[r["task"]]
        tdir = run_dir / "trials" / f"{r['task']}-{r['arm']}-{r['try']}"
        extra = (cfg.get("arm_files") or {}).get(r["arm"])
        g = grade(task, eval_dir, tdir / "workdir", runner_for(eval_dir.parent.name, cfg, task), grader_py,
                  skip=(extra["dest"],) if extra else ())
        r.setdefault("original_grade", {"pass": r.get("pass"), "reason": r.get("reason"),
                                        "checker_error": r.get("checker_error", False)})
        r.pop("checker_error", None)
        r.update(g)
        r["regraded"] = {"checker_sha256": sha256(eval_dir / task["checker"]), "why": why}
        (tdir / "record.json").write_text(json.dumps(r, indent=2))
        print(f"  {tdir.name}: {r['original_grade']['reason'][:60]!r} -> {r['reason'][:60]!r}")
    meta = {k: v for k, v in summary.items() if k not in ("tiers", "total_cost_usd", "excluded", "timeouts",
                                                          "isolation_ok", "trials")}
    meta["regraded"] = sorted(set(meta.get("regraded", [])) | set(task_ids))
    tasks_run = list(dict.fromkeys(r["task"] for r in summary["trials"]))
    new = summarize(summary["trials"], cfg, tasks_run, summary["arm_order"], meta)
    (run_dir / "summary.json").write_text(json.dumps(new, indent=2))
    write_markdown(new, run_dir / "summary.md")
    return 0


def recheck(run_dir, eval_dir, cfg):
    """Redo the arm-CLAUDE.md match from the hashes saved in each record (after a fix to the comparison),
    and rebuild summary.json / summary.md. Every change is noted in the record."""
    summary = json.loads((run_dir / "summary.json").read_text())
    for r in summary["trials"]:
        iso = r.get("isolation") or {}
        arm_file = cfg["arms"].get(r["arm"])
        if not arm_file or "instruction_files" not in iso:
            continue
        text = (eval_dir / arm_file).read_text()
        want_s = hashlib.sha256(strip_comments(text).encode()).hexdigest()
        loaded = any(f["content_stripped_sha256"] == want_s or f["sha256"] == want_s for f in iso["instruction_files"])
        msg = "arm CLAUDE.md not loaded, or its content differs from the arm file"
        if loaded and msg in iso["problems"]:
            iso["problems"].remove(msg)
            iso["claude_md_loaded"] = True
            iso["ok"] = not iso["problems"]
            iso["rechecked"] = ("CLAUDE.md match redone from saved hashes after fixing the comparison to collapse blank "
                                "lines left by stripped HTML comments, as Claude Code does")
            if iso["ok"]:
                r.pop("isolation_error", None)
            path = run_dir / "trials" / f"{r['task']}-{r['arm']}-{r['try']}" / "record.json"
            path.write_text(json.dumps(r, indent=2))
            print(f"  {r['task']}-{r['arm']}-{r['try']}: isolation now {'ok' if iso['ok'] else iso['problems']}")
    meta = {k: v for k, v in summary.items() if k not in ("tiers", "total_cost_usd", "excluded", "timeouts",
                                                          "isolation_ok", "trials")}
    tasks_run = list(dict.fromkeys(r["task"] for r in summary["trials"]))
    new = summarize(summary["trials"], cfg, tasks_run, summary["arm_order"], meta)
    (run_dir / "summary.json").write_text(json.dumps(new, indent=2))
    write_markdown(new, run_dir / "summary.md")
    print((run_dir / "summary.md").read_text())
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("company")
    ap.add_argument("--tasks", help="comma list of task ids (default all)")
    ap.add_argument("--tier", help="only tasks in this tier (basics, workflows)")
    ap.add_argument("--arms", help="comma list of arms (default all in eval.json)")
    ap.add_argument("--tries", type=int, default=1)
    # Default 1: parallel agents share the machine and have killed each other's test servers.
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--label", default="run")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--repeat", type=int, default=1, help="with --selftest: run only the reference, N times")
    ap.add_argument("--sandbox-test", action="store_true")
    ap.add_argument("--regrade", help="run dir: regrade the --tasks trials with the current checkers")
    ap.add_argument("--why", default="", help="with --regrade: reason recorded in each record")
    ap.add_argument("--resume", help="run dir: keep finished trials, rerun harness errors and missing trials")
    ap.add_argument("--cost-cap", type=float, help="with --jobs 1: start no new trial once total cost passes this")
    ap.add_argument("--cost-already", type=float, default=0.0, help="cost of earlier runs that count toward --cost-cap")
    ap.add_argument("--recheck", help="run dir: redo the CLAUDE.md match from saved hashes and rebuild the summary")
    a = ap.parse_args()

    eval_dir, cfg, tasks = load_company(a.company)
    only = set(a.tasks.split(",")) if a.tasks else None
    grader_py = ensure_env(a.company, "grader", cfg["grader_requirements"])
    if a.tier:
        tasks = [t for t in tasks if t.get("tier") == a.tier]

    if a.selftest:
        picked = [t for t in tasks if not only or t["id"] in only]
        sys.exit(0 if selftest(a.company, eval_dir, cfg, picked, grader_py, a.repeat) else 1)
    if a.regrade:
        sys.exit(regrade(Path(a.regrade), eval_dir, cfg, only or set(), a.why))
    if a.recheck:
        sys.exit(recheck(Path(a.recheck), eval_dir, cfg))
    if a.sandbox_test:
        sys.exit(0 if sandbox_test(a.company, eval_dir, cfg, grader_py) else 1)

    if shutil.which("claude") is None:
        sys.exit("claude CLI not found on PATH")
    run_tasks = [t for t in tasks if not only or t["id"] in only]
    missing = (only or set()) - {t["id"] for t in run_tasks}
    if missing:
        sys.exit(f"unknown task ids: {sorted(missing)}")
    arms = a.arms.split(",") if a.arms else cfg["default_arms"]
    check_frozen(cfg, eval_dir, arms)
    if a.resume:
        out_dir = Path(a.resume).resolve()
    else:
        stamp = datetime.now().strftime("%Y%m%d-%H%M")
        out_dir = eval_dir / "runs" / f"{a.label}-{stamp}"
    out_dir.mkdir(parents=True, exist_ok=True)
    done = {}
    if a.resume:   # keep every finished trial; rerun harness errors and trials never reached
        for f in (out_dir / "trials").glob("*/record.json"):
            r = json.loads(f.read_text())
            if not r.get("harness_error"):
                done[(r["task"], r["arm"], r["try"])] = r
        print(f"resuming {out_dir.name}: {len(done)} finished trials kept")
    started = datetime.now().isoformat(timespec="seconds")
    print(f"{a.company}: {len(run_tasks)} tasks x {len(arms)} arms x {a.tries} tries -> {out_dir}")

    jobs = [(t, arm, k) for k in range(1, a.tries + 1) for t in run_tasks for arm in arms]
    stopped = None
    if a.jobs == 1:
        records, spent = [], a.cost_already
        for j in jobs:
            if (j[0]["id"], j[1], j[2]) in done:
                records.append(done[(j[0]["id"], j[1], j[2])])
                continue
            if records and records[-1].get("rate_limited"):
                stopped = f"stopped early: the API rejected a run (usage limit); {len(jobs) - len(records)} trials not run"
                print(stopped, flush=True)
                break
            if a.cost_cap is not None and spent > a.cost_cap:
                stopped = (f"stopped early: total cost ${spent:.2f} (including ${a.cost_already:.2f} from earlier runs) "
                           f"passed the ${a.cost_cap:.2f} cap; {len(jobs) - len(records)} trials not run")
                print(stopped, flush=True)
                break
            r = run_trial(a.company, j[0], j[1], j[2], eval_dir, cfg, grader_py, out_dir)
            records.append(r)
            spent += r.get("cost_usd") or 0
    else:
        with ThreadPoolExecutor(max_workers=a.jobs) as ex:
            records = list(ex.map(lambda j: run_trial(a.company, j[0], j[1], j[2], eval_dir, cfg,
                                                      grader_py, out_dir), jobs))
    meta = {"company": a.company, "label": a.label, "tier": a.tier, "model": cfg["model"], "arm_order": arms,
            "arm_sha256": arm_hashes(cfg, eval_dir), "frozen_arms": cfg.get("frozen_arms") or {},
            "agent_requirements": cfg["agent_requirements"], "agent_tools": cfg["agent_tools"], "tries": a.tries,
            "started": started, "finished": datetime.now().isoformat(timespec="seconds"),
            "claude_cli": subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip()}
    meta["stopped_early"] = stopped
    summary = summarize(records, cfg, [t["id"] for t in run_tasks], arms, meta)
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2))
    write_markdown(summary, out_dir / "summary.md")
    print((out_dir / "summary.md").read_text())
    if stopped:
        sys.exit(3)


if __name__ == "__main__":
    main()
