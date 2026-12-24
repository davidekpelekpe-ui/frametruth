"""Check and read exports from the Dicesky Annotation Lab (schema ``dicesky.annotation-project``).

The lab writes ``schema_version`` 2.x. Annotations carry a ``type``
(``temporal_segment``, ``audio_region``, ``frame_box``, ``frame_polygon`` and others),
times in seconds as ``start_s`` / ``end_s``, and normalized 0..1 coordinates.
An older, flatter layout (``version``, ``kind``, ``start``, ``end``, ``track``) is still read,
so earlier files keep working.
"""
from __future__ import annotations

SCHEMA = "dicesky.annotation-project"
REVIEW_STATES = {"pending", "accepted", "changes_requested", "rejected", "adjudicated"}
NEEDS_REASON = {"rejected", "changes_requested"}
TEMPORAL_TYPES = {"temporal_segment", "audio_region"}


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) != float("inf")


def _unit(x) -> bool:
    return _num(x) and 0.0 <= x <= 1.0


def _span(a: dict):
    """(start, end) in seconds from either layout, or None."""
    s = a.get("start_s", a.get("start"))
    e = a.get("end_s", a.get("end"))
    return (s, e) if ("start_s" in a or "end_s" in a or "start" in a or "end" in a) else None


def validate_lab_export(o) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(o, dict):
        return {"errors": ["export must be a JSON object"], "warnings": [], "n_annotations": 0}
    if o.get("schema") != SCHEMA:
        errors.append(f"schema must be {SCHEMA!r}")
    ver = o.get("schema_version", o.get("version"))
    if not isinstance(ver, str) or not ver:
        errors.append("schema_version missing")
    elif not ver.startswith("2."):
        warnings.append(f"schema_version {ver} is not 2.x; checks may not fit")

    p = o.get("project")
    if not isinstance(p, dict):
        errors.append("project missing")
    else:
        for k in ("id", "name", "type"):
            if not isinstance(p.get(k), str) or not p.get(k):
                errors.append(f"project.{k} missing")

    r = o.get("rubric")
    if not isinstance(r, dict):
        errors.append("rubric missing")
    else:
        if not isinstance(r.get("version"), int) or isinstance(r.get("version"), bool) or r["version"] < 1:
            errors.append("rubric.version must be an integer >= 1")
        if not isinstance(r.get("script"), str):
            errors.append("rubric.script must be text")
        elif not r["script"].strip():
            warnings.append("rubric.script is empty")

    fps = o.get("fps")
    if fps is not None and (not _num(fps) or fps <= 0):
        errors.append("fps must be a positive number")

    track_ids: set[str] = set()
    tracks = o.get("tracks")
    if not isinstance(tracks, list):
        errors.append("tracks must be a list")
    else:
        for t in tracks:
            tid = t.get("id") if isinstance(t, dict) else None
            if not isinstance(tid, str) or not tid:
                errors.append("track without id")
            elif tid in track_ids:
                errors.append(f"duplicate track id {tid}")
            else:
                track_ids.add(tid)
            if isinstance(t, dict) and not t.get("name"):
                warnings.append(f"track {tid} has no name")

    anns = o.get("annotations")
    n = 0
    if not isinstance(anns, list):
        errors.append("annotations must be a list")
    else:
        n = len(anns)
        seen: set[str] = set()
        for i, a in enumerate(anns):
            if not isinstance(a, dict):
                errors.append(f"annotations[{i}] must be an object")
                continue
            aid = a.get("id")
            tag = f"annotation {aid if aid else i}"
            if not isinstance(aid, str) or not aid:
                errors.append(f"annotations[{i}] has no id")
            elif aid in seen:
                errors.append(f"duplicate annotation id {aid}")
            else:
                seen.add(aid)
            typ = a.get("type", a.get("kind"))
            if not isinstance(typ, str) or not typ:
                errors.append(f"{tag}: type missing")
            if not isinstance(a.get("label"), str) or not a.get("label", "").strip():
                errors.append(f"{tag}: label is empty")
            tr = a.get("track_id", a.get("track"))
            if tr is not None and track_ids and tr not in track_ids:
                errors.append(f"{tag}: track {tr!r} does not exist")
            sp = _span(a)
            if sp is not None:
                s, e = sp
                if not (_num(s) and _num(e)):
                    errors.append(f"{tag}: start and end must both be numbers")
                elif s < 0 or e < s:
                    errors.append(f"{tag}: need 0 <= start <= end (got {s}, {e})")
            elif typ in TEMPORAL_TYPES:
                errors.append(f"{tag}: {typ} needs start_s and end_s")
            if typ == "frame_box":
                vals = [a.get(k) for k in ("x", "y", "width", "height")]
                if not all(_num(v) for v in vals):
                    errors.append(f"{tag}: frame_box needs numeric x, y, width, height")
                else:
                    x, y, w, h = vals
                    if w <= 0 or h <= 0:
                        errors.append(f"{tag}: box has no area")
                    elif not (_unit(x) and _unit(y)) or x + w > 1 + 1e-6 or y + h > 1 + 1e-6:
                        errors.append(f"{tag}: box reaches outside the picture (use 0 to 1)")
            if typ == "frame_polygon":
                pts = a.get("points")
                if not isinstance(pts, list) or len(pts) < 3:
                    errors.append(f"{tag}: polygon needs 3 or more points")
                elif not all(isinstance(q, (list, tuple)) and len(q) == 2 and _unit(q[0]) and _unit(q[1]) for q in pts):
                    errors.append(f"{tag}: polygon points must be [x, y] pairs from 0 to 1")
            if typ in ("frame_box", "frame_polygon"):
                f = a.get("frame")
                if not isinstance(f, int) or isinstance(f, bool) or f < 0:
                    errors.append(f"{tag}: frame must be an integer >= 0")
            b = a.get("box")  # legacy layout
            if b is not None:
                ok = (isinstance(b, (list, tuple)) and len(b) == 4 and all(_num(v) for v in b)) or \
                     (isinstance(b, dict) and all(_num(b.get(k)) for k in ("x", "y", "w", "h")))
                if not ok:
                    errors.append(f"{tag}: box must be 4 numbers or {{x,y,w,h}}")
                else:
                    w, h = (b[2], b[3]) if not isinstance(b, dict) else (b["w"], b["h"])
                    if w <= 0 or h <= 0:
                        errors.append(f"{tag}: box has no area")
            rv = a.get("review")
            if rv is not None:
                if not isinstance(rv, dict) or not isinstance(rv.get("state"), str):
                    errors.append(f"{tag}: review needs a state")
                else:
                    if rv["state"] not in REVIEW_STATES:
                        warnings.append(f"{tag}: unknown review state {rv['state']!r}")
                    if rv["state"] in NEEDS_REASON and not str(rv.get("reason", "")).strip():
                        warnings.append(f"{tag}: {rv['state']} without a reason")

    audit = o.get("audit")
    if not isinstance(audit, list):
        warnings.append("audit log missing or not a list")
    elif any(not isinstance(x, dict) for x in audit):
        errors.append("audit entries must be objects")

    adj = o.get("adjudications")
    if isinstance(adj, list):
        open_n = sum(1 for j in adj if isinstance(j, dict) and j.get("status") != "Resolved")
        if open_n:
            warnings.append(f"{open_n} adjudication(s) not resolved")

    v = o.get("validation")
    if not isinstance(v, dict):
        warnings.append("validation summary missing")
    else:
        bad = v.get("errors")
        if isinstance(bad, list) and bad:
            warnings.append(f"export was made with {len(bad)} blocking error(s) still open")
        elif _num(bad) and bad > 0:
            warnings.append(f"export was made with {int(bad)} blocking error(s) still open")
    return {"errors": errors, "warnings": warnings, "n_annotations": n}


def lab_spans(o: dict) -> list[dict]:
    """Every annotation with numeric start and end, as {name,start,end}."""
    out = []
    for a in o.get("annotations", []):
        if not isinstance(a, dict):
            continue
        sp = _span(a)
        if sp and _num(sp[0]) and _num(sp[1]):
            out.append({"name": a.get("label", ""), "start": sp[0], "end": sp[1]})
    return out


def lab_first_error(o: dict, word: str = "error"):
    """Earliest start of a span whose label contains `word`; None if there is none."""
    times = [s["start"] for s in lab_spans(o) if word.lower() in s["name"].lower()]
    return min(times) if times else None


def lab_frame_shapes(o: dict) -> list[dict]:
    """Frame boxes and polygons: {type,label,frame,time_s}."""
    return [{"type": a["type"], "label": a.get("label", ""), "frame": a.get("frame"), "time_s": a.get("time_s")}
            for a in o.get("annotations", []) if isinstance(a, dict) and a.get("type") in ("frame_box", "frame_polygon")]
