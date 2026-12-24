"""Score a grader's answers against the engine verdict for each clip."""
from __future__ import annotations

from .clip import events_by_id
from .rubric import DEFAULT_RUBRIC, OUTCOMES, evaluate
from .stats import f1_at, med, tiou
from .timebase import frame_ms, frame_of

GRADES_SCHEMA = "frametruth.grades"
THRESHOLDS = (0.3, 0.5, 0.7)


def validate_grades(g) -> list[str]:
    errs: list[str] = []
    if not isinstance(g, dict) or g.get("schema") != GRADES_SCHEMA:
        return [f"schema must be {GRADES_SCHEMA!r}"]
    if not isinstance(g.get("grader"), str) or not g["grader"]:
        errs.append("grader name missing")
    items = g.get("grades")
    if not isinstance(items, list) or not items:
        return errs + ["grades must be a non-empty list"]
    seen = set()
    for it in items:
        cid = it.get("clip_id") if isinstance(it, dict) else None
        if not cid:
            errs.append("grade without clip_id")
            continue
        if cid in seen:
            errs.append(f"{cid}: graded twice in one file")
        seen.add(cid)
        ans = it.get("answers")
        if not isinstance(ans, dict) or not ans:
            errs.append(f"{cid}: answers missing")
            continue
        for k, v in ans.items():
            if v not in OUTCOMES:
                errs.append(f"{cid}: answer for {k} must be one of {OUTCOMES}, got {v!r}")
        t = it.get("first_error_t")
        if t is not None and (not isinstance(t, (int, float)) or isinstance(t, bool) or t < 0):
            errs.append(f"{cid}: first_error_t must be null or a number >= 0")
    return errs


def gold_spans(clip: dict) -> list[dict]:
    """Events a grader could mark: they must occur and be visible."""
    return [{"name": e["name"], "start": e["start"], "end": e["end"]}
            for e in clip["events"] if e.get("occurs", True) and e.get("visible", True)]


def score_grade(clip: dict, grade: dict, rubric: dict = DEFAULT_RUBRIC, tol_frames: int = 2) -> dict:
    gold = evaluate(clip, rubric)
    fps = clip["fps"]
    crit = []
    for c in rubric["criteria"]:
        cid = c["id"]
        want = gold["criteria"][cid]["outcome"]
        got = grade["answers"].get(cid)
        if got is None:
            status = "unanswered"
        elif got == want:
            status = "correct"
        elif want == "not_visible":
            status = "guessed"          # answered pass/fail where nothing could be seen
        elif got == "not_visible":
            status = "over_flagged"     # said it could not be seen, but it could
        else:
            status = "wrong"
        crit.append({"criterion": cid, "gold": want, "answer": got, "status": status})

    g_first = gold["first_error"]["t"] if gold["first_error"] else None
    p_first = grade.get("first_error_t")
    fe = {"gold_t": g_first, "pred_t": p_first, "err_ms": None, "err_frames": None, "status": None}
    if g_first is None and p_first is None:
        fe["status"] = "correct_none"
    elif g_first is None:
        fe["status"] = "false_alarm"
    elif p_first is None:
        fe["status"] = "missed"
    else:
        fe["err_ms"] = round((p_first - g_first) * 1000, 3)
        fe["err_frames"] = frame_of(p_first, fps) - frame_of(g_first, fps)
        fe["status"] = "hit" if abs(fe["err_frames"]) <= tol_frames else "off"

    warns = []
    said_fail = any(v == "fail" for v in grade["answers"].values())
    if said_fail and p_first is None:
        warns.append("marked a criterion as fail but gave no first_error_t")
    if p_first is not None and not said_fail:
        warns.append("gave first_error_t but marked no criterion as fail")
    if p_first is not None and p_first > clip["duration_s"] + 1e-9:
        warns.append("first_error_t is after the end of the clip")

    spans = None
    if grade.get("spans") is not None:
        gs = gold_spans(clip)
        ps = grade["spans"]
        mean_t = []
        for g in gs:
            best = max((tiou((g["start"], g["end"]), (p["start"], p["end"])) for p in ps if p["name"] == g["name"]), default=0.0)
            mean_t.append(best)
        spans = {"mean_tiou": sum(mean_t) / len(mean_t) if mean_t else None,
                 "f1": {str(th): f1_at(gs, ps, th) for th in THRESHOLDS}}
    return {"clip_id": clip["clip_id"], "criteria": crit, "first_error": fe, "spans": spans,
            "warnings": warns, "frame_ms": round(frame_ms(fps), 3)}


def score_all(clips: dict, grades_file: dict, rubric: dict = DEFAULT_RUBRIC, tol_frames: int = 2) -> dict:
    per, missing = [], []
    for item in grades_file["grades"]:
        clip = clips.get(item["clip_id"])
        if clip is None:
            missing.append(item["clip_id"])
            continue
        per.append(score_grade(clip, item, rubric, tol_frames))

    flat = [c for p in per for c in p["criteria"]]
    answered = [c for c in flat if c["status"] != "unanswered"]
    nv_gold = [c for c in answered if c["gold"] == "not_visible"]
    resolv = [c for c in answered if c["gold"] != "not_visible"]
    fes = [p["first_error"] for p in per]
    have_gold = [f for f in fes if f["gold_t"] is not None]
    hits = [f for f in have_gold if f["status"] == "hit"]
    both = [f for f in have_gold if f["err_ms"] is not None]
    span_rows = [p["spans"] for p in per if p["spans"]]

    def rate(a, b):
        return a / b if b else None

    summary = {
        "grader": grades_file.get("grader"),
        "synthetic": bool(grades_file.get("synthetic")),
        "n_clips": len(per),
        "n_criteria": len(answered),
        "accuracy": rate(sum(c["status"] == "correct" for c in answered), len(answered)),
        "guess_rate": rate(sum(c["status"] == "guessed" for c in nv_gold), len(nv_gold)),
        "n_not_visible_gold": len(nv_gold),
        "over_flag_rate": rate(sum(c["status"] == "over_flagged" for c in resolv), len(resolv)),
        "first_error": {
            "n_gold_errors": len(have_gold),
            "hit_rate": rate(len(hits), len(have_gold)),
            "missed": sum(f["status"] == "missed" for f in fes),
            "false_alarms": sum(f["status"] == "false_alarm" for f in fes),
            "mae_ms": (sum(abs(f["err_ms"]) for f in both) / len(both)) if both else None,
            "median_abs_ms": med([abs(f["err_ms"]) for f in both]),
            "tol_frames": tol_frames,
        },
        "spans": ({"mean_tiou": sum(s["mean_tiou"] for s in span_rows if s["mean_tiou"] is not None) /
                   max(1, sum(1 for s in span_rows if s["mean_tiou"] is not None)),
                   "f1": {str(th): _mean_f1(span_rows, str(th)) for th in THRESHOLDS}} if span_rows else None),
        "warnings": sum(len(p["warnings"]) for p in per),
    }
    return {"per_clip": per, "summary": summary, "unknown_clips": missing}


def _mean_f1(rows, key):
    vals = [r["f1"][key]["f1"] for r in rows]
    return sum(vals) / len(vals) if vals else None
