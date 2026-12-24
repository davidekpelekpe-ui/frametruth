# frametruth

QA tools for **timestamped, rubric-based video grading**. Standard library only. Runs on a phone in Termux.

Grading a clip is more than clicking pass or fail. A grader has to find the **first visible physical error**, put a **time on it**, say **not visible** instead of guessing, and give the same answer tomorrow that they gave today. `frametruth` measures those four habits.

> **Everything in this repository is synthetic.** The clips are event logs written by hand (`fixtures/clips/*.json`). No video is read or stored. The demo graders are simulated. Nothing here describes real people, real employers or real results. The validator refuses a clip that is not marked `"synthetic": true`, so third-party or confidential footage cannot be added by accident.

## What it measures

| Habit | Measure |
| --- | --- |
| Agree with the rubric | Agreement with a rule engine that works out the correct verdict from the clip's event log |
| Do not guess | **Guess rate**: how often a grader answered pass or fail where nothing was visible |
| Do not over-flag | **Over-flag rate**: said "not visible" when the event could be seen |
| Time the first error | **Hit rate** within N frames, mean and median absolute error in ms and frames, missed errors, false alarms |
| Mark events well | tIoU and F1 at 0.3, 0.5 and 0.7 for event spans |
| Be consistent | Two passes by the same grader at least 48 hours apart: percent agreement, **Cohen's kappa**, drift of the first-error time, presence flips |

## Try it (no install)

```bash
python -m frametruth score --clips fixtures/clips --grades fixtures/grades_demo_a.json
python -m frametruth selfcheck --a fixtures/grades_demo_a.json --b fixtures/grades_demo_b.json --clips fixtures/clips
python -m frametruth gold fixtures/clips/door_02.json
python -m pytest -q
```

Sample output for the simulated grader A over 20 synthetic clips:

```
Agreement with the engine                    93.3%
Guess rate (pass/fail where nothing visible) 25.0% of 4
First error hit rate (within 2 frames)       70.0%    missed 2, false alarms 1
Mean absolute error                          12.5 ms
Mean tIoU                                    0.943
```

Self-consistency between simulated passes A and B (48.5 hours apart): **88.3% agreement, kappa 0.673, 4 presence flips**.

## Commands

| Command | Purpose |
| --- | --- |
| `validate FILE` | Check a clip, rubric, grades file or Annotation Lab export. Exit code 1 on errors |
| `gold CLIP` | Show the engine's verdict for one clip, with the reason for each fail |
| `score --clips DIR --grades FILE [--rubric FILE] [--tol-frames N] [--json]` | Score a grader against the engine |
| `selfcheck --a FILE --b FILE [--clips DIR]` | Compare two passes by the same grader |
| `report --clips DIR --grades FILE [--b FILE] [--out FILE] [--title T]` | Write a Markdown report |
| `lab2grade EXPORT --clip ID --grader NAME --answers criterion=outcome ...` | Turn a **Dicesky Annotation Lab** export into a grades file |

The default rubric (`fixtures/rubric_default.json`) has three criteria: events happen in a plausible order, objects change state only after their visible cause, and the clip ends in a reasonable state. Write your own rubric as JSON using the same three checks (`order`, `cause`, `end_state`) with your own labels and weights.

## Work from the Annotation Lab

1. In the lab, mark the events on a clip you recorded yourself (or one of the synthetic demos) and, if you see a physical error, add a segment whose label contains `error`.
2. Export JSON. `frametruth validate export.json` checks it. The lab's frame boxes and polygons are checked too (inside the picture, 3 or more points, a valid frame number).
3. `frametruth lab2grade export.json --clip door_02 --grader me --answers event_order=pass state_after_cause=fail end_state=pass > mine.json`
4. `frametruth score --clips fixtures/clips --grades mine.json`

## Limits, stated plainly

- The engine judges **event logs**, not pixels. It can say that "the door swings before the hand touches it" is wrong. It cannot look at a video.
- The rubric is small and made for hands and everyday objects. A different task needs a different rubric.
- The demo grades are simulated. Kappa from 20 synthetic clips shows how the tool behaves, not how any person grades.
- Kappa below 10 clips is unstable. The tool tells you so.

## Repository layout

```
frametruth/    the package (timebase, stats, clip, rubric, scoring, selfcheck, labschema, report, cli)
fixtures/      20 synthetic clips, demo grades A and B, a default rubric, two sample lab exports
tools/         make_fixtures.py rebuilds every fixture
tests/         67 tests, stdlib plus pytest
docs/          METHOD, HOW_TO_USE_IN_TERMUX, CASE_STUDY_TEMPLATE
```

Licence: MIT. See `LICENSE`.
