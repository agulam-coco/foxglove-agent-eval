# Foxglove Python SDK coding-agent eval

How often does a coding agent write working Foxglove Python SDK code, and do Foxglove's agent docs or a skill file change that?

## What was tested

- **Model:** `claude-sonnet-5-5` through Claude Code 2.1.353 (Claude Code)
- **SDK:** `foxglove-sdk==0.34.0`
- **Agent tools:** Read, Write, Edit, Glob, Grep, Bash
- **Setups:**
  - `plain`: no context file.
  - `docs`: Foxglove's [coding-agents page](https://docs.foxglove.dev/docs/agents/coding-agents) as `CLAUDE.md`, with one added line pointing to local copies of the SDK pages it links. You download all of these (see below). The eval used snapshots from 2026-12-20.
  - `skill`: a short skill file written from the public SDK package (`arms/skill.md`).
- **Tasks:** 10 workflow tasks (several requirements in one job, 90 trials, the headline) and 20 basics tasks (one SDK feature each, 60 trials).
- **Grading:** an automatic checker per task runs the agent's `solution.py` in a clean environment.

## Results

Every setup passed every trial, so **this eval shows no difference in pass rate**. The tasks were too easy to separate the setups on success. A later [follow-up on the Teleop panel](#follow-up-the-teleop-panels-publish-rate) did find a difference, on different tasks.

Pass rates are after a checker fix: w08 first failed one try in all three setups (see caveats). The original verdicts are under `original_grade` in the workflows `summary.json`.

### Workflows (headline)

| Setup | Passed | Median cost | Median time | Median turns | Total cost |
|---|---|---|---|---|---|
| plain | 30/30 | $0.103 | 25.8s | 4 | $3.09 |
| docs | 30/30 | $0.123 | 24.6s | 6 | $3.88 |
| skill | 30/30 | $0.089 | 19.2s | 3 | $2.84 |

Median per-task difference from plain:

| Setup vs. plain | Cost | Time | Turns | Pass rate |
|---|---|---|---|---|
| docs | +$0.026 (real, p=0.002) | +2.8s (not shown, p=0.754) | +2 (real, p=0.031) | no difference |
| skill | -$0.002 (not shown, p=0.344) | -3.0s (not shown, p=0.109) | -1 (not shown, p=0.289) | no difference |

### Basics

The skill file was tuned on these tasks, so its numbers here are not a fair comparison.

| Setup | Passed | Median cost | Median time | Median turns | Total cost |
|---|---|---|---|---|---|
| plain | 20/20 | $0.051 | 13.6s | 3 | $1.11 |
| docs | 20/20 | $0.088 | 16.9s | 4 | $1.81 |
| skill | 20/20 | $0.052 | 10.9s | 3 | $1.17 |

Median per-task difference from plain:

| Setup vs. plain | Cost | Time | Turns | Pass rate |
|---|---|---|---|---|
| docs | +$0.033 (real, p<0.001) | +3.6s (real, p=0.012) | +1 (real, p<0.001) | no difference |
| skill | +$0.004 (real, p=0.012) | -2.2s (not shown, p=0.115) | -0.5 (real, p=0.039) | no difference |

The two reported runs cost $13.89 in total.

## Caveats

All caveats from `results.json`:

- The task contract tells agents not to ask questions, so the docs page's "ask the user first" advice wasn't tested.
- Tasks state requirements explicitly, so this measures whether agents can implement a specified job with the SDK, not whether they'd know what a robotics user needs.
- Basics-tier skill numbers are tuned on this tier (skill.md v1 was tuned on basics, then frozen before the workflows tier was written).
- A difference is called real only if an exact sign test across tasks (paired with plain) gives p < 0.05.
- Bash runs sandboxed with no web access, and no arm has WebFetch or WebSearch; the docs arm reads frozen local copies of the SDK pages linked from coding-agents.md.
- The w08 checker was fixed mid-eval and w08 was regraded.
- The first workflows run was aborted because of leftover test servers.
- 4 trials were rejected for the usage limit and rerun.

## Follow-up: the Teleop panel's publish rate

Run 2026-12-22 with `claude-sonnet-5-5` and `foxglove-sdk==0.34.0`. The full write-up is [finding.md](companies/foxglove/finding.md); the data is under `teleop` in `results.json`.

The Teleop panel publishes at 1 Hz by default. An agent writing a robot program has to set a stop-on-silence timeout longer than that gap, or the robot stops between messages.

**Task h1** (jog a winch from the Teleop panel), 8 tries per setup:

| Setup | What the agent gets | Passed |
|---|---|---|
| `plain` | nothing | 1/8 |
| `skill` | the skill file from above | 2/8 |
| `docs-panels` | the `docs` setup plus the Teleop and 3D panel pages | 8/8 |
| `skill-rate` | the skill file plus one line giving the publish rate | 8/8 |

The other tasks, 3 tries per setup (`l05` also had 1 pilot try, not counted here):

| Task | `plain` | `skill` | `docs-panels` | `skill-rate` |
|---|---|---|---|---|
| `l05` (drive a robot with Teleop) | 0/3 | 0/3 | 1/3 | not run |
| `l05b` (`l05` with the stop limit stated) | 3/3 | 1/3 | 3/3 | 3/3 |
| `h3` (harm check, no Teleop) | 3/3 | 3/3 | 3/3 | 3/3 |

`results.json` calls `docs-panels` by the name `docs`. The `l05` runs used an earlier version of it with the Teleop page only.

### What this does not show

- It is one model in one coding agent, with few tries.
- The Teleop page and the skill line were added after `l05` failed, and `h1` was written afterward to have the same cause. This is not a blind test of the fix.
- The 5 extra `h1` tries per setup were run after seeing the first 3.
- The checkers accept 80% of expected travel, so some timeouts of 1.0 s or less pass.
- Both `l05` failures with `docs-panels` came from rules the prompt did not state.
- The checkers send messages the way the panels do. They do not run the Foxglove app.

### Run it

```
python3 evals/harness/fetch_docs.py
python3 evals/harness/run.py foxglove --selftest --tasks l05,l05b,h1,h3
python3 evals/harness/run.py foxglove --tasks h1 --arms plain,docs-panels,skill,skill-rate --tries 8 --label h1
```

The runs above were made with a newer copy of the harness than the one here. This one has a small change to run the two new setups, and the trials have not been rerun with it. Their run folders are not included, so the `source` paths in `results.json` point to files that aren't here.

## Rerun it

### Requirements

- macOS (grading uses `sandbox-exec`). The reported runs used macOS 15.5.
- Python 3 with `venv` (tested with 3.14.6). The harness installs the pinned packages from PyPI on first use.
- Claude Code CLI, signed in (the reported runs used 2.1.353). Agent runs use your account and count against its usage limits or bill.

Run everything from the repo root.

### Download Foxglove's pages first

No Foxglove pages are **included** in this repo. To run the `docs` setup, download them first:

```
python3 evals/harness/fetch_docs.py
```

It rebuilds `companies/foxglove/eval/arms/docs.md` (the coding-agents page plus our one added line), downloads the SDK pages listed in `eval.json` into `arms/docs-pages/`, and checks every file against its recorded hash. Git ignores both. The eval used snapshots from 2026-12-20.

If a page has changed since then, the script names it and stops, and the harness won't run the `docs` setup. You can still run the other two with `--arms plain,skill`. To run `docs` on newer pages you have to update the changed hash in `eval.json`, and your results may differ from the ones above.

### Check the harness first

```
python3 evals/harness/run.py foxglove --selftest        # reference solutions pass, empty and near-miss ones fail; no agent cost
python3 evals/harness/run.py foxglove --sandbox-test    # both sandboxes hold (runs the agent twice, small cost)
```

t16 (a live server task) occasionally fails the selftest on its first run because of timing. If it does, run it again with `--selftest --tasks t16`.

### Run the eval

```
python3 evals/harness/run.py foxglove --tier workflows --tries 3 --label full-workflows
python3 evals/harness/run.py foxglove --tier basics --tries 1 --label full-basics
```

Keep the default `--jobs 1`; parallel trials share ports and CPU. Add `--cost-cap <dollars>` to limit spend. `evals/harness/README.md` covers resuming and regrading.

### Build a results file

```
python3 evals/harness/results.py foxglove \
  --headline companies/foxglove/eval/runs/full-workflows-<stamp> \
  --also companies/foxglove/eval/runs/full-basics-<stamp> \
  --out my-results.json
```

Use `--out` so the published `results.json` isn't overwritten. The last three caveats above were added by hand and describe the original runs only.

## What's in here

| Path | What it is |
|---|---|
| `evals/harness/` | runner, grader and results builder |
| `companies/foxglove/eval/` | `eval.json`, `tasks.jsonl`, `checkers/`, `reference/`, `fixtures/`, `arms/`, `results.json`, and `finding.md` one level up |
| `companies/foxglove/eval/runs/` | summaries of the two reported runs |

Raw agent transcripts and the code the agents wrote are not included, so the published trials can't be regraded from this repo. Development, pilot and aborted runs named in `eval.json` or the caveats are not included either.

Foxglove's pages aren't included.

This is an independent eval, not affiliated with Foxglove. I'm a student looking for a summer 2027 internship.

## License

MIT, see `LICENSE`. It does not cover the Foxglove pages you download.
