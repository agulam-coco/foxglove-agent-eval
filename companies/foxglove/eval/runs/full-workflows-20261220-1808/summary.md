# foxglove eval: full-workflows

Model: `claude-sonnet-5-5` (Claude Code 2.1.353 (Claude Code)). Run 2026-12-20T21:11:45 to 2026-12-20T21:45:27. Pins: foxglove-sdk==0.34.0. Tries per task per arm: 3.
Arm files (sha256, first 12): plain -, docs 8640cb4c579b v2, skill 98dc5f13b5b8 v1.

- The task contract tells agents not to ask questions, so the docs page's "ask the user first" advice wasn't tested.
- Tasks state requirements explicitly, so this measures whether agents can implement a specified job with the SDK, not whether they'd know what a robotics user needs.

Regraded after a checker fix: w08 (original verdicts kept in each record.json under original_grade).

## Headline: workflows tier

| Arm | Passed | Pass rate | Median cost | Median time | Median turns | Timeouts | Excluded | Total cost |
|---|---|---|---|---|---|---|---|---|
| plain | 30/30 | 100% | $0.103 | 26s | 4 | 0 | 0 | $3.09 |
| docs | 30/30 | 100% | $0.123 | 25s | 6 | 0 | 0 | $3.88 |
| skill | 30/30 | 100% | $0.089 | 19s | 3 | 0 | 0 | $2.84 |

Pass rates count only valid trials (harness errors, checker crashes and failed isolation checks are excluded and listed below). Timed-out trials are graded on what they wrote and counted.

Per-task paired differences (median over tries; arm minus plain):

| Task | plain cost | docs Δcost | skill Δcost | plain time | docs Δtime | skill Δtime | plain turns | docs Δturns | skill Δturns |
|---|---|---|---|---|---|---|---|---|---|
| w01 | $0.094 | +$0.018 | −$0.019 | 20s | +3s | −2s | 3 | +3 | ±0 |
| w02 | $0.080 | +$0.017 | −$0.001 | 23s | −3s | −7s | 5 | ±0 | −2 |
| w03 | $0.100 | +$0.027 | −$0.006 | 26s | −2s | −7s | 5 | ±0 | −2 |
| w04 | $0.098 | +$0.059 | +$0.015 | 32s | +11s | +5s | 4 | +3 | ±0 |
| w05 | $0.084 | +$0.027 | +$0.002 | 24s | −3s | −5s | 6 | ±0 | −3 |
| w06 | $0.148 | +$0.004 | −$0.048 | 38s | +8s | −4s | 5 | +2 | −1 |
| w07 | $0.107 | +$0.066 | −$0.002 | 38s | +12s | −2s | 3 | +5 | +1 |
| w08 | $0.113 | +$0.026 | +$0.031 | 46s | +2s | +1s | 3 | +4 | +1 |
| w09 | $0.105 | +$0.000 | −$0.030 | 22s | −3s | −5s | 5 | ±0 | −2 |
| w10 | $0.072 | +$0.043 | −$0.001 | 16s | +7s | −1s | 4 | +2 | −1 |
| **median Δ** |  | +$0.026 | −$0.002 |  | +3s | −3s |  | +2 | −1 |

| Task | plain | docs | skill |
|---|---|---|---|
| w01 | P P P | P P P | P P P |
| w02 | P P P | P P P | P P P |
| w03 | P P P | P P P | P P P |
| w04 | P P P | P P P | P P P |
| w05 | P P P | P P P | P P P |
| w06 | P P P | P P P | P P P |
| w07 | P P P | P P P | P P P |
| w08 | P P P | P P P | P P P |
| w09 | P P P | P P P | P P P |
| w10 | P P P | P P P | P P P |

P pass, F fail, X excluded.

## Timeouts

None.

## Excluded from pass rates

None.

## Isolation

90/90 trials passed the isolation check: the arm's CLAUDE.md loaded (docs, skill) or none did (plain), no user CLAUDE.md, user skills, non-builtin plugins, hooks, MCP servers or memory, no web tools, and the Bash sandbox on.

Total cost: $9.81.

## Every trial

| Trial | Result | Cost | Time | Turns | Tools | Sandbox denials | Reason |
|---|---|---|---|---|---|---|---|
| w01-plain-1 | PASS | $0.09 | 19.9s | 3 | Bash 2 | 0 | ok |
| w01-docs-1 | PASS | $0.09 | 18.3s | 3 | Bash 2 | 0 | ok |
| w01-skill-1 | PASS | $0.08 | 17.5s | 3 | Bash 2 | 0 | ok |
| w02-plain-1 | PASS | $0.12 | 24.0s | 5 | Bash 4 | 0 | ok |
| w02-docs-1 | PASS | $0.10 | 21.4s | 5 | Bash 4 | 0 | ok |
| w02-skill-1 | PASS | $0.08 | 15.6s | 3 | Bash 2 | 0 | ok |
| w03-plain-1 | PASS | $0.10 | 26.1s | 6 | Bash 5 | 0 | ok |
| w03-docs-1 | PASS | $0.12 | 22.6s | 4 | Bash 3 | 0 | ok |
| w03-skill-1 | PASS | $0.09 | 18.3s | 3 | Bash 2 | 0 | ok |
| w04-plain-1 | PASS | $0.10 | 31.3s | 4 | Bash 3 | 0 | ok |
| w04-docs-1 | PASS | $0.16 | 39.3s | 7 | Bash 5, Read 1 | 0 | ok |
| w04-skill-1 | PASS | $0.11 | 37.2s | 5 | Bash 4 | 0 | ok |
| w05-plain-1 | PASS | $0.11 | 26.2s | 6 | Bash 5 | 0 | ok |
| w05-docs-1 | PASS | $0.11 | 21.2s | 6 | Bash 5 | 0 | ok |
| w05-skill-1 | PASS | $0.09 | 19.3s | 3 | Bash 2 | 0 | ok |
| w06-plain-1 | PASS | $0.15 | 38.0s | 7 | Bash 5, Write 1 | 0 | ok |
| w06-docs-1 | PASS | $0.13 | 35.4s | 6 | Bash 4, Write 1 | 0 | ok |
| w06-skill-1 | PASS | $0.09 | 32.4s | 3 | Bash 2 | 0 | ok |
| w07-plain-1 | PASS | $0.11 | 37.6s | 3 | Bash 2 | 0 | ok |
| w07-docs-1 | PASS | $0.17 | 49.1s | 10 | Bash 8, Write 1 | 1 | ok |
| w07-skill-1 | PASS | $0.10 | 35.4s | 4 | Bash 2, Write 1 | 0 | ok |
| w08-plain-1 | PASS | $0.11 | 46.3s | 3 | Bash 2 | 0 | ok |
| w08-docs-1 | PASS | $0.15 | 48.7s | 7 | Bash 6 | 0 | ok |
| w08-skill-1 | PASS | $0.14 | 48.4s | 4 | Bash 3 | 0 | ok |
| w09-plain-1 | PASS | $0.09 | 23.0s | 6 | Bash 5 | 0 | ok |
| w09-docs-1 | PASS | $0.13 | 19.1s | 5 | Bash 4 | 0 | ok |
| w09-skill-1 | PASS | $0.08 | 15.7s | 3 | Bash 2 | 0 | ok |
| w10-plain-1 | PASS | $0.07 | 15.0s | 4 | Bash 3 | 0 | ok |
| w10-docs-1 | PASS | $0.12 | 25.0s | 8 | Bash 7 | 0 | ok |
| w10-skill-1 | PASS | $0.07 | 14.0s | 3 | Bash 2 | 0 | ok |
| w01-plain-2 | PASS | $0.09 | 18.8s | 3 | Bash 2 | 0 | ok |
| w01-docs-2 | PASS | $0.12 | 23.0s | 6 | Bash 5 | 0 | ok |
| w01-skill-2 | PASS | $0.07 | 15.0s | 2 | Bash 1 | 0 | ok |
| w02-plain-2 | PASS | $0.07 | 18.9s | 4 | Bash 3 | 0 | ok |
| w02-docs-2 | PASS | $0.07 | 16.5s | 5 | Bash 4 | 0 | ok |
| w02-skill-2 | PASS | $0.08 | 15.8s | 4 | Bash 2, Write 1 | 0 | ok |
| w03-plain-2 | PASS | $0.10 | 27.8s | 4 | Bash 3 | 0 | ok |
| w03-docs-2 | PASS | $0.13 | 27.5s | 6 | Bash 5 | 0 | ok |
| w03-skill-2 | PASS | $0.10 | 24.2s | 4 | Bash 3 | 0 | ok |
| w04-plain-2 | PASS | $0.10 | 37.7s | 4 | Bash 3 | 0 | ok |
| w04-docs-2 | PASS | $0.21 | 76.7s | 13 | Bash 12 | 0 | ok |
| w04-skill-2 | PASS | $0.11 | 37.7s | 3 | Bash 2 | 0 | ok |
| w05-plain-2 | PASS | $0.08 | 21.9s | 5 | Bash 4 | 0 | ok |
| w05-docs-2 | PASS | $0.12 | 24.9s | 6 | Bash 5 | 0 | ok |
| w05-skill-2 | PASS | $0.09 | 18.8s | 4 | Bash 3 | 0 | ok |
| w06-plain-2 | PASS | $0.15 | 38.5s | 5 | Bash 4 | 0 | ok |
| w06-docs-2 | PASS | $0.18 | 49.1s | 9 | Bash 8 | 0 | ok |
| w06-skill-2 | PASS | $0.10 | 37.4s | 4 | Bash 3 | 0 | ok |
| w07-plain-2 | PASS | $0.11 | 34.2s | 3 | Bash 2 | 0 | ok |
| w07-docs-2 | PASS | $0.14 | 42.8s | 6 | Bash 5 | 0 | ok |
| w07-skill-2 | PASS | $0.11 | 39.0s | 3 | Bash 2 | 0 | ok |
| w08-plain-2 | PASS | $0.13 | 57.1s | 5 | Bash 4 | 0 | ok |
| w08-docs-2 | PASS | $0.14 | 49.5s | 7 | Bash 6 | 0 | ok |
| w08-skill-2 | PASS | $0.15 | 44.3s | 6 | Bash 4, Write 1 | 0 | ok |
| w09-plain-2 | PASS | $0.11 | 21.3s | 5 | Bash 4 | 0 | ok |
| w09-docs-2 | PASS | $0.11 | 17.7s | 4 | Bash 3 | 0 | ok |
| w09-skill-2 | PASS | $0.08 | 17.6s | 4 | Bash 3 | 0 | ok |
| w10-plain-2 | PASS | $0.07 | 16.3s | 3 | Bash 2 | 0 | ok |
| w10-docs-2 | PASS | $0.10 | 23.1s | 6 | Bash 5 | 0 | ok |
| w10-skill-2 | PASS | $0.08 | 18.9s | 4 | Bash 3 | 0 | ok |
| w01-plain-3 | PASS | $0.14 | 24.0s | 6 | Bash 5 | 0 | ok |
| w01-docs-3 | PASS | $0.11 | 24.4s | 7 | Bash 6 | 0 | ok |
| w01-skill-3 | PASS | $0.08 | 19.2s | 5 | Bash 3, Write 1 | 0 | ok |
| w02-plain-3 | PASS | $0.08 | 22.8s | 5 | Bash 4 | 0 | ok |
| w02-docs-3 | PASS | $0.12 | 19.5s | 4 | Bash 3 | 0 | ok |
| w02-skill-3 | PASS | $0.07 | 15.3s | 3 | Bash 2 | 0 | ok |
| w03-plain-3 | PASS | $0.09 | 25.4s | 5 | Bash 4 | 0 | ok |
| w03-docs-3 | PASS | $0.13 | 23.8s | 5 | Bash 4 | 0 | ok |
| w03-skill-3 | PASS | $0.09 | 19.2s | 3 | Bash 2 | 0 | ok |
| w04-plain-3 | PASS | $0.10 | 32.3s | 3 | Bash 2 | 0 | ok |
| w04-docs-3 | PASS | $0.15 | 43.4s | 7 | Bash 6 | 0 | ok |
| w04-skill-3 | PASS | $0.14 | 37.2s | 4 | Bash 3 | 0 | ok |
| w05-plain-3 | PASS | $0.08 | 23.8s | 6 | Bash 5 | 0 | ok |
| w05-docs-3 | PASS | $0.11 | 20.2s | 5 | Bash 4 | 0 | ok |
| w05-skill-3 | PASS | $0.09 | 18.0s | 3 | Bash 2 | 0 | ok |
| w06-plain-3 | PASS | $0.10 | 30.9s | 4 | Bash 3 | 0 | ok |
| w06-docs-3 | PASS | $0.15 | 46.0s | 7 | Bash 6 | 0 | ok |
| w06-skill-3 | PASS | $0.11 | 34.4s | 5 | Bash 4 | 0 | ok |
| w07-plain-3 | PASS | $0.12 | 37.9s | 4 | Bash 3 | 0 | ok |
| w07-docs-3 | PASS | $0.17 | 55.5s | 8 | Bash 7 | 0 | ok |
| w07-skill-3 | PASS | $0.11 | 35.6s | 4 | Bash 2, Write 1 | 0 | ok |
| w08-plain-3 | PASS | $0.11 | 44.4s | 3 | Bash 2 | 0 | ok |
| w08-docs-3 | PASS | $0.12 | 46.5s | 6 | Bash 5 | 0 | ok |
| w08-skill-3 | PASS | $0.11 | 47.5s | 3 | Bash 2 | 0 | ok |
| w09-plain-3 | PASS | $0.10 | 22.2s | 4 | Bash 3 | 0 | ok |
| w09-docs-3 | PASS | $0.09 | 22.3s | 5 | Bash 4 | 0 | ok |
| w09-skill-3 | PASS | $0.07 | 18.1s | 3 | Bash 2 | 0 | ok |
| w10-plain-3 | PASS | $0.11 | 23.9s | 6 | Bash 5 | 0 | ok |
| w10-docs-3 | PASS | $0.12 | 19.9s | 6 | Bash 5 | 0 | ok |
| w10-skill-3 | PASS | $0.07 | 15.5s | 3 | Bash 2 | 0 | ok |
