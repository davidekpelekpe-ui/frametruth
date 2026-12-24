# Method

## Why a rule engine instead of "ground truth" video
A video grader's answers can be checked against something only if the correct answer is known. Real footage rarely comes with one. So each synthetic clip is an **event log**: what happens, when it starts and ends, what caused it, and what had to happen first. The engine (`frametruth/rubric.py`) works out the verdict from the log with three checks.

| Check | Rule | Where the error time lands |
| --- | --- | --- |
| `order` | An event listed as coming *after* another must not start before that one starts. It also fails if the earlier event never happens | Start of the event that came too early |
| `cause` | An effect starts only after its visible cause starts, and the cause must actually happen. A *sustained* effect (such as a pour) may outlast its cause by 0.3 s (inertia); after that it fails | Start of the effect, or the moment the grace period ends |
| `end_state` | The final state is plausible. If it is out of view, the answer is `not_visible` | The end-state time |

`not_visible` is a real answer. Events marked `"visible": false` cannot be judged. A grader who answers pass or fail there has **guessed**. A grader who says `not_visible` where the event was visible has **over-flagged**.

## Timing
`frame = round(time x fps)`, half rounds up, zero-based. A hit means the grader's first-error time is within N frames of the engine's (default 2). 60 fps clips are strict (33 ms), 24 fps clips are looser (83 ms), and the report shows both milliseconds and frames so the difference is visible.

## Consistency
`selfcheck` takes two grade files from the **same** grader. It reports percent agreement and Cohen's kappa over every (clip, criterion) answer, how far the first-error time moved, and **presence flips** (an error in one pass and none in the other). It warns when the passes are less than 48 hours apart (memory does the work) or fewer than 10 clips are shared (kappa is unstable).

## What would make the tool wrong
- A rubric rule that does not fit the task. Fix the rubric, not the grader.
- A clip log that disagrees with the rule engine. The tests check the engine against the hand-written `expected` block of all 20 clips.
- Small samples. Read agreement before kappa, and never read either as a skill level.

## Feynman check
Explain in your own words: why does a guess on a `not_visible` item count against the grader even when the answer happens to be right? (Because the item had no visible evidence, so a correct pass was luck, and luck does not repeat.)
