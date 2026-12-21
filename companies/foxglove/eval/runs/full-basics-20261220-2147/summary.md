# foxglove eval: full-basics

Model: `claude-sonnet-5-5` (Claude Code 2.1.353 (Claude Code)). Run 2026-12-20T21:47:05 to 2026-12-20T22:06:36. Pins: foxglove-sdk==0.34.0. Tries per task per arm: 1.
Arm files (sha256, first 12): plain -, docs 8640cb4c579b v2, skill 98dc5f13b5b8 v1.

- The task contract tells agents not to ask questions, so the docs page's "ask the user first" advice wasn't tested.
- Tasks state requirements explicitly, so this measures whether agents can implement a specified job with the SDK, not whether they'd know what a robotics user needs.

## basics tier

The skill file was tuned on this tier, so its basics numbers aren't a fair comparison.

| Arm | Passed | Pass rate | Median cost | Median time | Median turns | Timeouts | Excluded | Total cost |
|---|---|---|---|---|---|---|---|---|
| plain | 20/20 | 100% | $0.051 | 14s | 3 | 0 | 0 | $1.11 |
| docs | 20/20 | 100% | $0.088 | 17s | 4 | 0 | 0 | $1.81 |
| skill (tuned on this tier) | 20/20 | 100% | $0.052 | 11s | 3 | 0 | 0 | $1.17 |

Pass rates count only valid trials (harness errors, checker crashes and failed isolation checks are excluded and listed below). Timed-out trials are graded on what they wrote and counted.

Per-task paired differences (median over tries; arm minus plain):

| Task | plain cost | docs Δcost | skill (tuned on this tier) Δcost | plain time | docs Δtime | skill Δtime | plain turns | docs Δturns | skill Δturns |
|---|---|---|---|---|---|---|---|---|---|
| t01 | $0.050 | +$0.027 | +$0.002 | 14s | +0s | −3s | 4 | ±0 | −1 |
| t02 | $0.052 | +$0.050 | +$0.005 | 11s | +7s | +1s | 3 | +2 | +1 |
| t03 | $0.045 | +$0.040 | +$0.001 | 10s | +4s | −2s | 3 | +1 | ±0 |
| t04 | $0.034 | +$0.012 | +$0.009 | 8s | −0s | −2s | 3 | ±0 | −1 |
| t05 | $0.047 | +$0.029 | +$0.003 | 11s | +4s | −2s | 4 | ±0 | −1 |
| t06 | $0.045 | +$0.033 | +$0.009 | 11s | +2s | +0s | 3 | +1 | ±0 |
| t07 | $0.044 | +$0.075 | −$0.001 | 12s | +4s | −4s | 3 | +1 | −1 |
| t08 | $0.052 | +$0.046 | +$0.016 | 13s | +10s | +1s | 4 | +2 | ±0 |
| t09 | $0.092 | +$0.005 | −$0.050 | 16s | +9s | −8s | 4 | +4 | −2 |
| t10 | $0.043 | +$0.056 | +$0.001 | 12s | +5s | −5s | 3 | +2 | −1 |
| t11 | $0.062 | +$0.006 | −$0.016 | 15s | −2s | −6s | 4 | ±0 | −2 |
| t12 | $0.043 | +$0.048 | +$0.005 | 10s | +6s | −2s | 3 | +2 | ±0 |
| t13 | $0.046 | +$0.011 | −$0.002 | 10s | +0s | −3s | 3 | ±0 | −1 |
| t14 | $0.075 | +$0.054 | +$0.013 | 21s | +4s | +7s | 3 | +1 | +1 |
| t15 | $0.047 | +$0.021 | +$0.004 | 16s | +1s | −6s | 3 | +1 | ±0 |
| t16 | $0.054 | +$0.009 | +$0.008 | 18s | −1s | −2s | 3 | ±0 | ±0 |
| t17 | $0.051 | +$0.015 | +$0.008 | 15s | +2s | +1s | 3 | ±0 | −1 |
| t18 | $0.062 | +$0.052 | +$0.015 | 17s | +8s | +2s | 3 | +4 | ±0 |
| t19 | $0.097 | +$0.034 | +$0.022 | 31s | −7s | −11s | 4 | ±0 | −1 |
| t20 | $0.067 | +$0.069 | +$0.004 | 21s | +5s | −2s | 3 | +3 | ±0 |
| **median Δ** |  | +$0.033 | +$0.004 |  | +4s | −2s |  | +1 | −0.5 |

| Task | plain | docs | skill (tuned on this tier) |
|---|---|---|---|
| t01 | P | P | P |
| t02 | P | P | P |
| t03 | P | P | P |
| t04 | P | P | P |
| t05 | P | P | P |
| t06 | P | P | P |
| t07 | P | P | P |
| t08 | P | P | P |
| t09 | P | P | P |
| t10 | P | P | P |
| t11 | P | P | P |
| t12 | P | P | P |
| t13 | P | P | P |
| t14 | P | P | P |
| t15 | P | P | P |
| t16 | P | P | P |
| t17 | P | P | P |
| t18 | P | P | P |
| t19 | P | P | P |
| t20 | P | P | P |

P pass, F fail, X excluded.

## Timeouts

None.

## Excluded from pass rates

None.

## Isolation

60/60 trials passed the isolation check: the arm's CLAUDE.md loaded (docs, skill) or none did (plain), no user CLAUDE.md, user skills, non-builtin plugins, hooks, MCP servers or memory, no web tools, and the Bash sandbox on.

Total cost: $4.09.

## Every trial

| Trial | Result | Cost | Time | Turns | Tools | Sandbox denials | Reason |
|---|---|---|---|---|---|---|---|
| t01-plain-1 | PASS | $0.05 | 13.9s | 4 | Bash 3 | 0 | ok |
| t01-docs-1 | PASS | $0.08 | 14.4s | 4 | Bash 3 | 0 | ok |
| t01-skill-1 | PASS | $0.05 | 10.8s | 3 | Bash 2 | 0 | ok |
| t02-plain-1 | PASS | $0.05 | 11.0s | 3 | Bash 2 | 0 | ok |
| t02-docs-1 | PASS | $0.10 | 18.0s | 5 | Bash 4 | 0 | ok |
| t02-skill-1 | PASS | $0.06 | 11.6s | 4 | Bash 3 | 0 | ok |
| t03-plain-1 | PASS | $0.04 | 9.8s | 3 | Bash 2 | 0 | ok |
| t03-docs-1 | PASS | $0.08 | 13.3s | 4 | Bash 3 | 0 | ok |
| t03-skill-1 | PASS | $0.05 | 7.6s | 3 | Bash 1, Write 1 | 0 | ok |
| t04-plain-1 | PASS | $0.03 | 8.0s | 3 | Bash 2 | 0 | ok |
| t04-docs-1 | PASS | $0.05 | 7.8s | 3 | Bash 2 | 0 | ok |
| t04-skill-1 | PASS | $0.04 | 5.7s | 2 | Bash 1 | 0 | ok |
| t05-plain-1 | PASS | $0.05 | 11.0s | 4 | Bash 3 | 0 | ok |
| t05-docs-1 | PASS | $0.08 | 15.3s | 4 | Bash 3 | 0 | ok |
| t05-skill-1 | PASS | $0.05 | 8.7s | 3 | Bash 2 | 0 | ok |
| t06-plain-1 | PASS | $0.05 | 11.4s | 3 | Bash 2 | 0 | ok |
| t06-docs-1 | PASS | $0.08 | 13.8s | 4 | Bash 3 | 0 | ok |
| t06-skill-1 | PASS | $0.05 | 11.6s | 3 | Bash 2 | 0 | ok |
| t07-plain-1 | PASS | $0.04 | 12.1s | 3 | Bash 2 | 0 | ok |
| t07-docs-1 | PASS | $0.12 | 15.9s | 4 | Bash 3 | 0 | ok |
| t07-skill-1 | PASS | $0.04 | 7.7s | 2 | Bash 1 | 0 | ok |
| t08-plain-1 | PASS | $0.05 | 13.3s | 4 | Bash 3 | 0 | ok |
| t08-docs-1 | PASS | $0.10 | 23.5s | 6 | Bash 5 | 0 | ok |
| t08-skill-1 | PASS | $0.07 | 14.1s | 4 | Bash 3 | 0 | ok |
| t09-plain-1 | PASS | $0.09 | 16.2s | 4 | Bash 3 | 0 | ok |
| t09-docs-1 | PASS | $0.10 | 25.0s | 8 | Bash 7 | 0 | ok |
| t09-skill-1 | PASS | $0.04 | 8.6s | 2 | Bash 1 | 0 | ok |
| t10-plain-1 | PASS | $0.04 | 11.9s | 3 | Bash 2 | 0 | ok |
| t10-docs-1 | PASS | $0.10 | 17.2s | 5 | Bash 4 | 0 | ok |
| t10-skill-1 | PASS | $0.04 | 7.2s | 2 | Bash 1 | 0 | ok |
| t11-plain-1 | PASS | $0.06 | 14.7s | 4 | Bash 3 | 0 | ok |
| t11-docs-1 | PASS | $0.07 | 12.4s | 4 | Bash 3 | 0 | ok |
| t11-skill-1 | PASS | $0.05 | 8.5s | 2 | Bash 1 | 0 | ok |
| t12-plain-1 | PASS | $0.04 | 10.3s | 3 | Bash 2 | 0 | ok |
| t12-docs-1 | PASS | $0.09 | 15.8s | 5 | Bash 4 | 0 | ok |
| t12-skill-1 | PASS | $0.05 | 8.5s | 3 | Bash 1, Write 1 | 0 | ok |
| t13-plain-1 | PASS | $0.05 | 10.3s | 3 | Bash 2 | 0 | ok |
| t13-docs-1 | PASS | $0.06 | 10.8s | 3 | Bash 2 | 0 | ok |
| t13-skill-1 | PASS | $0.04 | 7.1s | 2 | Bash 1 | 0 | ok |
| t14-plain-1 | PASS | $0.08 | 20.9s | 3 | Bash 2 | 0 | ok |
| t14-docs-1 | PASS | $0.13 | 24.8s | 4 | Bash 3 | 0 | ok |
| t14-skill-1 | PASS | $0.09 | 27.6s | 4 | Bash 3 | 0 | ok |
| t15-plain-1 | PASS | $0.05 | 16.4s | 3 | Bash 2 | 0 | ok |
| t15-docs-1 | PASS | $0.07 | 17.6s | 4 | Bash 3 | 0 | ok |
| t15-skill-1 | PASS | $0.05 | 10.9s | 3 | Bash 1, Write 1 | 0 | ok |
| t16-plain-1 | PASS | $0.05 | 17.8s | 3 | Bash 2 | 0 | ok |
| t16-docs-1 | PASS | $0.06 | 16.6s | 3 | Bash 2 | 0 | ok |
| t16-skill-1 | PASS | $0.06 | 16.1s | 3 | Bash 2 | 0 | ok |
| t17-plain-1 | PASS | $0.05 | 14.7s | 3 | Bash 2 | 0 | ok |
| t17-docs-1 | PASS | $0.07 | 17.1s | 3 | Bash 2 | 0 | ok |
| t17-skill-1 | PASS | $0.06 | 15.5s | 2 | Bash 1 | 0 | ok |
| t18-plain-1 | PASS | $0.06 | 16.7s | 3 | Bash 2 | 0 | ok |
| t18-docs-1 | PASS | $0.11 | 24.3s | 7 | Bash 6 | 0 | ok |
| t18-skill-1 | PASS | $0.08 | 18.6s | 3 | Bash 2 | 0 | ok |
| t19-plain-1 | PASS | $0.10 | 31.4s | 4 | Bash 3 | 0 | ok |
| t19-docs-1 | PASS | $0.13 | 24.6s | 4 | Bash 3 | 0 | ok |
| t19-skill-1 | PASS | $0.12 | 20.3s | 3 | Bash 2 | 0 | ok |
| t20-plain-1 | PASS | $0.07 | 21.4s | 3 | Bash 2 | 0 | ok |
| t20-docs-1 | PASS | $0.14 | 26.8s | 6 | Bash 5 | 0 | ok |
| t20-skill-1 | PASS | $0.07 | 19.4s | 3 | Bash 2 | 0 | ok |
