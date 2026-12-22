# Coding agents and the Teleop panel's publish rate

## Finding
Without the Teleop panel's 1 Hz default publish rate in front of it, claude-sonnet-5-5 set the robot's stop-on-silence timeout to 1.0 s or less in 31 of 31 trials (22 at 0.5 s), no longer than the gap between the panel's messages; with the rate in front of it, 25 of 25 used 1.8 s or more.

## What was tested
- **Tasks:** write a Python program that lets Foxglove drive a simulator. l05: drive a robot with Teleop. l05b: l05 with the 3D panel and a 3 s stop limit stated. h1: jog a winch with Teleop. h3: click a goal in the 3D panel (no Teleop).
- **Model and versions:** claude-sonnet-5-5; Claude Code 2.1.355 (l05) and 2.1.356 (l05b, h1, h3); foxglove-sdk 0.34.0.
- **Date:** all runs 2026-12-22.
- **Tries:** h1 had 3 tries per setup, then 5 more with nothing changed (8 in all). l05 had 1 pilot try and 3 more; l05b and h3 had 3.
- **Setups:** *plain* (nothing added); *docs* (Foxglove's coding agents page and linked SDK pages; panel pages added later as a fix); *skill* (my own skill file, not Foxglove's); *skill-rate* (skill plus one line giving the 1 Hz default).
- **Grading:** scripted checkers that send messages the way the panels do and read the simulator's log. The panels' behavior was observed by hand in Foxglove app 3.8.0; the checkers do not run the Foxglove app.

## Results
Values are listed per try. "Rate" is the Teleop rate the agent stated in its code or reply.

| Task, setup | Timeout (s) | Rate (Hz) | Passed |
|---|---|---|---|
| l05 pilot, plain | 0.5 | 5 | 0/1 |
| l05 pilot, docs without Teleop page | 0.5 | 10 | 0/1 |
| l05 pilot, skill | 0.5 | none | 0/1 |
| l05, plain | 0.5, 0.5, 0.5 | none, 10, none | 0/3 |
| l05, skill | 0.5, 0.5, 0.5 | none, none, none | 0/3 |
| l05, docs + Teleop page | 2.0, 2.0, 2.5 | 1, 1, 1 | 1/3 |
| l05b, plain | 1.0, 1.0, 1.0 | none, none, none | 3/3 |
| l05b, skill | 0.5, 1.0, 0.5 | none, none, none | 1/3 |
| l05b, docs + panel pages | 2.0, 2.0, 2.0 | 1, 1, 1 | 3/3 |
| l05b, skill-rate | 2.2, 2.0, 2.0 | 1, 1, 1 | 3/3 |
| h1 first 3, plain | 0.5, 1.0, 0.5 | none, 5, 5 | 1/3 |
| h1 first 3, skill | 0.5, 0.5, 0.5 | none, none, none | 0/3 |
| h1 first 3, docs + panel pages | 2.0, 2.0, 2.0 | 1, 1, 1 | 3/3 |
| h1 first 3, skill-rate | 2.0, 2.0, 2.0 | 1, 1, 1 | 3/3 |
| h1 extra 5, plain | 0.5, 0.75, 0.7, 0.5, 0.5 | none in all 5 | 0/5 |
| h1 extra 5, skill | 1.0, 0.5, 0.8, 0.5, 0.5 | none in all 5 | 2/5 |
| h1 extra 5, docs + panel pages | 2.0, 1.8, 2.0, 2.0, 2.0 | 1 in all 5 | 5/5 |
| h1 extra 5, skill-rate | 2.0, 2.0, 2.0, 2.0, 2.0 | 1 in all 5 | 5/5 |
| h3, each of the four setups | none on the click | not applicable | 3/3 each |

The two l05 docs failures were not short timeouts: one logged the pose in a form the checker does not count as visible, and one used 2.5 s against an unstated 2.5 s limit. l05b states both rules.

## Main cause
The agent has to guess how often the panel publishes. In h1, one plain agent wrote:

```python
WATCHDOG_S = 0.5   # Teleop republishes while a button is held (default 5 Hz)
```

The default is 1 Hz ([Teleop panel docs](https://docs.foxglove.dev/docs/visualization/panels/teleop), checked 2026-12-22). The winch stopped between messages: while the button was held for 3.7 s it ran 1.92 m of 3.70 m.

## The fix and its effect
Put the rate in front of the agent, either with the Teleop panel's docs page or with one line in a skill file:

> **Teleop panel rate:** it publishes at 1 Hz by default while a button is held, so any stop-on-silence timeout must be well over 1 s.

| | plain | docs + panel pages | skill | skill-rate |
|---|---|---|---|---|
| h1, first 3 (the fix was not written for it) | 1/3 | 3/3 | 0/3 | 3/3 |
| h1, extra 5 | 0/5 | 5/5 | 2/5 | 5/5 |
| h1, combined 8 | 1/8 | 8/8 | 2/8 | 8/8 |
| h3 (harm check) | 3/3 | 3/3 | 3/3 | 3/3 |

The pages Foxglove's coding agents page links for SDK work did not include the Teleop page.

## What this does not show
- **Much about rates of failure.** At most eight tries per task and setup (h1), and the extra five were run after I saw the first three.
- **A blind fix.** The Teleop page and the skill line were added after I saw l05 fail. h1 was written afterward too, to have the same cause.
- **That 1.0 s is safe.** Seven passes (three on h1, four on l05b) used 1.0 s or less. At 1.0 s, equal to the send gap, any delay can stop the robot briefly; at 0.8 s (one h1 pass) it should stop between every pair of messages. The checkers accept 80% of expected travel, which lets this through.
- **Anything about other models or agents.** One model, in one coding agent.

## Disclosure
I'm a student looking for a summer 2027 internship. I am not affiliated with Foxglove.
