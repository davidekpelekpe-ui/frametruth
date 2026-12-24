"""Intra-annotator consistency: grade the same clips twice, 48 hours apart, then compare."""
from __future__ import annotations

from datetime import datetime

from .stats import cohen_kappa, med
from .timebase import frame_ms

MIN_GAP_H = 48
MIN_CLIPS = 10


def _hours_between(a: str | None, b: str | None):
    try:
        return abs((datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds()) / 3600
    except (TypeError, ValueError):
        return None


def selfcheck(a_file: dict, b_file: dict, clips: dict | None = None) -> dict:
    a = {g["clip_id"]: g for g in a_file["grades"]}
    b = {g["clip_id"]: g for g in b_file["grades"]}
    common = sorted(set(a) & set(b))
    notes: list[str] = []
    gap = _hours_between(a_file.get("graded_at"), b_file.get("graded_at"))
    if gap is None:
        notes.append("graded_at is missing or not ISO 8601, so the 48 hour gap could not be checked")
    elif gap < MIN_GAP_H:
        notes.append(f"only {gap:.1f} hours between the two passes; the protocol asks for {MIN_GAP_H}+ so memory does not do the work")
    if len(common) < MIN_CLIPS:
        notes.append(f"only {len(common)} clips in common; kappa is unstable under {MIN_CLIPS}")
    if set(a) != set(b):
        notes.append(f"{len(set(a) ^ set(b))} clips were graded in only one pass and are ignored")

    la, lb, per_crit = [], [], {}
    for cid in common:
        for k in sorted(set(a[cid]["answers"]) & set(b[cid]["answers"])):
            x, y = a[cid]["answers"][k], b[cid]["answers"][k]
            la.append(x)
            lb.append(y)
            per_crit.setdefault(k, []).append(x == y)

    drift, flips, detail = [], 0, []
    for cid in common:
        ta, tb = a[cid].get("first_error_t"), b[cid].get("first_error_t")
        if (ta is None) != (tb is None):
            flips += 1
            detail.append({"clip_id": cid, "a": ta, "b": tb, "note": "error in one pass only"})
        elif ta is not None:
            d = abs(ta - tb) * 1000
            drift.append(d)
            row = {"clip_id": cid, "a": ta, "b": tb, "drift_ms": round(d, 3)}
            if clips and cid in clips:
                row["drift_frames"] = round(d / frame_ms(clips[cid]["fps"]), 2)
            detail.append(row)

    return {
        "n_clips": len(common),
        "n_labels": len(la),
        "percent_agreement": (sum(x == y for x, y in zip(la, lb)) / len(la)) if la else None,
        "kappa": cohen_kappa(la, lb),
        "per_criterion_agreement": {k: sum(v) / len(v) for k, v in per_crit.items()},
        "first_error": {"n_compared": len(drift), "median_drift_ms": med(drift),
                        "max_drift_ms": max(drift) if drift else None,
                        "presence_flips": flips},
        "detail": detail,
        "gap_hours": gap,
        "notes": notes,
    }
