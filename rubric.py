"""Rubric engine: grade a synthetic clip against weighted criteria.

Three outcomes per criterion:
  pass         the rule holds and the evidence is visible
  fail         the rule is broken and the evidence is visible
  not_visible  the evidence cannot be seen, so the rule can be neither passed nor failed

not_visible is never counted as pass or fail. A grader who guesses instead is
scored as "guessed" in scoring.py.
"""
from __future__ import annotations

from .clip import events_by_id
from .timebase import frame_of

EPS = 1e-9
GRACE_S = 0.3  # a sustained effect may outlast its cause by this long (inertia)
OUTCOMES = ("pass", "fail", "not_visible")
CHECKS = {"order", "cause", "end_state"}

DEFAULT_RUBRIC = {
    "schema": "frametruth.rubric",
    "version": "1.0",
    "name": "Hands and everyday objects",
    "criteria": [
        {"id": "event_order", "label": "Events happen in a plausible order", "weight": 2, "check": "order"},
        {"id": "state_after_cause", "label": "Objects move or change state only after their visible cause (contact, tilt)", "weight": 3, "check": "cause"},
        {"id": "end_state", "label": "The clip ends in a reasonable state", "weight": 2, "check": "end_state"},
    ],
}


def validate_rubric(r) -> list[str]:
    errs: list[str] = []
    if not isinstance(r, dict) or r.get("schema") != "frametruth.rubric":
        return ["rubric schema must be 'frametruth.rubric'"]
    crit = r.get("criteria")
    if not isinstance(crit, list) or not crit:
        return ["criteria must be a non-empty list"]
    seen = set()
    for c in crit:
        cid = c.get("id") if isinstance(c, dict) else None
        if not cid or cid in seen:
            errs.append(f"bad or duplicate criterion id {cid!r}")
            continue
        seen.add(cid)
        w = c.get("weight")
        if not isinstance(w, (int, float)) or isinstance(w, bool) or w <= 0:
            errs.append(f"{cid}: weight must be > 0")
        if c.get("check") not in CHECKS:
            errs.append(f"{cid}: check must be one of {sorted(CHECKS)}")
    return errs


def _res(outcome, t=None, event=None, reason=""):
    return {"outcome": outcome, "error_t": t, "event_id": event, "reason": reason}


def _combine(findings: list[dict]) -> dict:
    fails = [f for f in findings if f["outcome"] == "fail"]
    if fails:
        return min(fails, key=lambda f: (f["error_t"], f["event_id"] or ""))
    nv = [f for f in findings if f["outcome"] == "not_visible"]
    if nv:
        return nv[0]
    return _res("pass", reason="no violation found")


def check_order(clip: dict) -> dict:
    ev = events_by_id(clip)
    out = []
    for e in clip["events"]:
        for dep_id in e.get("after", []):
            d = ev[dep_id]
            if not e.get("visible", True) or not d.get("visible", True):
                out.append(_res("not_visible", event=e["id"], reason=f"{e['name']} or {d['name']} cannot be seen"))
            elif not d.get("occurs", True):
                out.append(_res("fail", e["start"], e["id"], f"{e['name']} happens but {d['name']} never does"))
            elif e["start"] < d["start"] - EPS:
                out.append(_res("fail", e["start"], e["id"], f"{e['name']} starts before {d['name']}"))
    return _combine(out)


def check_cause(clip: dict) -> dict:
    ev = events_by_id(clip)
    out = []
    for e in clip["events"]:
        cid = e.get("caused_by")
        if not cid:
            continue
        c = ev[cid]
        if not e.get("visible", True) or not c.get("visible", True):
            out.append(_res("not_visible", event=e["id"], reason=f"{e['name']} or its cause {c['name']} cannot be seen"))
            continue
        if not c.get("occurs", True):
            out.append(_res("fail", e["start"], e["id"], f"{e['name']} happens but {c['name']} never does"))
            continue
        if e["start"] < c["start"] - EPS:
            out.append(_res("fail", e["start"], e["id"], f"{e['name']} starts before its cause {c['name']}"))
        if e.get("sustained") and e["end"] > c["end"] + GRACE_S + EPS:
            out.append(_res("fail", round(c["end"] + GRACE_S, 6), e["id"], f"{e['name']} keeps going after {c['name']} ended"))
    return _combine(out)


def check_end_state(clip: dict) -> dict:
    es = clip["end_state"]
    if not es.get("visible", True):
        return _res("not_visible", reason=f"end state ({es.get('description', '')}) is out of view")
    if not es["plausible"]:
        return _res("fail", es["t"], None, es.get("description", "end state is not plausible"))
    return _res("pass", reason="end state is plausible")


_CHECKERS = {"order": check_order, "cause": check_cause, "end_state": check_end_state}


def evaluate(clip: dict, rubric: dict = DEFAULT_RUBRIC) -> dict:
    """Engine verdict for one clip: per-criterion outcome, weighted score, first error."""
    results = {}
    for c in rubric["criteria"]:
        results[c["id"]] = _CHECKERS[c["check"]](clip)
    total = sum(c["weight"] for c in rubric["criteria"])
    resolved = sum(c["weight"] for c in rubric["criteria"] if results[c["id"]]["outcome"] != "not_visible")
    passed = sum(c["weight"] for c in rubric["criteria"] if results[c["id"]]["outcome"] == "pass")
    first = None
    for c in rubric["criteria"]:  # rubric order breaks exact ties
        r = results[c["id"]]
        if r["outcome"] == "fail" and (first is None or r["error_t"] < first["t"] - EPS):
            first = {"t": r["error_t"], "criterion": c["id"], "event_id": r["event_id"],
                     "reason": r["reason"], "frame": frame_of(r["error_t"], clip["fps"])}
    return {
        "clip_id": clip["clip_id"],
        "criteria": results,
        "score": (passed / resolved) if resolved else None,
        "coverage": resolved / total,
        "first_error": first,
        "unverifiable": [c["id"] for c in rubric["criteria"] if results[c["id"]]["outcome"] == "not_visible"],
    }
