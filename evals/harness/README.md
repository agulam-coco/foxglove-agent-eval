# Eval harness

Runs a coding agent (`claude -p`) on one company's tasks under several setups ("arms") and grades
every attempt with an automatic checker. Company-agnostic: everything company-specific lives in
`companies/<slug>/eval/`.

```
python3 evals/harness/fetch_docs.py foxglove                              # download the docs arm's pages (first time)
python3 evals/harness/run.py foxglove --selftest                          # prove the checkers, no agent, no cost
python3 evals/harness/run.py foxglove --selftest --tasks w04 --repeat 5   # reference only, 5 times (timing checkers)
python3 evals/harness/run.py foxglove --sandbox-test                      # prove both sandboxes hold (~$0.06)
python3 evals/harness/run.py foxglove --recheck <run dir>                 # redo isolation match, rebuild summary
python3 evals/harness/run.py foxglove --resume <run dir> --tries 3        # keep finished trials, run the rest
python3 evals/harness/run.py foxglove --regrade <run dir> --tasks w08 --why "..."  # regrade after a checker fix
python3 evals/harness/run.py foxglove --tasks t03,t08,t18 --label pilot   # small run
python3 evals/harness/run.py foxglove --tries 3 --label full              # every task, 3 tries per arm
```

Options: `--tier basics|workflows`, `--tasks t03,w04`, `--arms plain,skill`, `--jobs N` (default 1).

- `--resume <run dir>` reruns harness errors and missing trials. Pass the same `--tier`, `--tries` and `--label` as the
  first run. `--cost-cap` with `--cost-already` stops new trials once the total passes the cap. Kept trials are not
  added again, so `--cost-already` must include what they cost.
- `--regrade <run dir>` regrades the `--tasks` trials from their saved workdirs with the current checker, at no agent
  cost. Each record keeps its first verdict under `original_grade`.
- `--recheck <run dir>` redoes the arm CLAUDE.md match from saved hashes, after a fix to the comparison.

Keep `--jobs 1` for real runs. In a parallel run, agents tested servers on hard-coded ports, then killed
each other's processes to free them (`kill <pid>`, `pkill -f solution.py`). One of those kills ended another
trial's agent before it reported its cost. Agents' Bash now runs sandboxed and can't signal anything outside
its sandbox, but parallel trials still share loopback ports and CPU, which skews timing checks.

## What one trial does
1. Makes a fresh temp dir **outside this repo**, so the repo's CLAUDE.md, the checkers, and the
   reference solutions aren't in the agent's context. Copies in the task's fixture files.
2. Writes the arm's context file (if any) as `CLAUDE.md` in that dir. The `plain` arm gets none. An arm
   listed in `eval.json` `arm_files` also gets that folder copied in (the docs arm gets `./docs/`).
3. Makes a venv in that dir with only the pinned packages and puts it first on PATH.
4. Runs `claude -p` with the task prompt plus contract on stdin with a pinned model, `--tools` set to exactly
   `agent_tools`, `--setting-sources project` (no user settings or hooks), `--strict-mcp-config` (no MCP
   servers), and `--settings` that turn auto-memory off, turn on Claude Code's Bash sandbox (writes only in
   the temp dir, no signals to outside processes, loopback only, no web), and deny Read/Edit on this repo and
   `~/.claude`. The full event stream is saved. When the agent exits, everything left in its process group
   is killed.
4b. Checks isolation from the stream's init event and the session transcript: the arm's CLAUDE.md was loaded
   (or none, for plain), and no user CLAUDE.md, user skills, non-builtin plugins, hooks, MCP servers, memory
   or web tools reached the agent. Only the facts are kept in `record.json`; the transcript holds account
   details, so it is deleted, never copied into the repo. A trial that fails this is excluded.
5. Copies what the agent wrote into a fresh grading dir (dropping any outputs it made while testing),
   restores the fixtures, and runs the task's checker under `sandbox-exec` (writes only in the grading
   temp dir, no signals outside, loopback only). The checker reruns `solution.py` with a separate clean
   "runner" venv, so packages the agent installed don't help it pass.

## What the report shows
- The workflows tier is the headline. Basics-tier skill numbers are labelled "tuned on this tier".
- Pass rates count valid trials only. Harness errors, checker crashes and failed isolation checks are
  excluded and listed separately. Timeouts are listed separately (and still graded).
- Medians for cost, time and turns, plus per-task paired differences against plain.

## Company layout (`companies/<slug>/eval/`)
| File | What it is |
|---|---|
| `eval.json` | model, arms, pinned packages, prompt contract, budget and timeout |
| `tasks.jsonl` | one task per line: `id`, `tier`, `title`, `prompt`, `checker`, `files`, `outputs`, `timeout`, optional `extra_requirements` (pinned packages added for that task only, for both the agent and grading) |
| `checkers/tNN.py` | runs the solution, prints `{"pass": bool, "reason": str}` last |
| `reference/<id>.py` | known-good solution. `--selftest` requires it to pass and an empty solution to fail |
| `reference/<id>.nearmiss-<what>.py` | plausible wrong solution; `--selftest` requires it to fail. Every workflows task needs one |
| `fixtures/` | input files the tasks name |
| `arms/*.md` | context per arm, written as CLAUDE.md |
| `eval.json` `frozen_arms` | sha256 per frozen arm file. The harness refuses to run an arm whose file no longer matches |
| `runs/<label>-<stamp>/` | `summary.md`, `summary.json`, and `trials/<task>-<arm>-<try>/` (stream, workdir, record) |

## Rules it keeps
- It never writes `results.json`. Turning a run into `eval/results.json` is a
  separate step that someone decides to take.
- Failed trials are never dropped. Harness errors, checker crashes and isolation failures are listed
  separately from agent failures and kept out of pass rates.
- Live-server tasks bind to 127.0.0.1 on a free port. Nothing runs against a live company system.
- Budget: `max_budget_usd_per_trial` in eval.json caps each agent run.
