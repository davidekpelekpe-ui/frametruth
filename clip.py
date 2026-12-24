"""Synthetic clip event logs: load and validate.

A clip file describes what happens in an imaginary short video as a list of
timed events. It is NOT video. Every file must say "synthetic": true.
"""
from __future__ import annotations

import json
from pathlib import Path

CLIP_SCHEMA = "frametruth.clip"
KINDS = {"motion", "contact", "state_change"}


def load_json(path: str | Path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def load_clip(path: str | Path) -> dict:
    clip = load_json(path)
    problems = validate_clip(clip)
    if problems:
        raise ValueError(f"{path}: " + "; ".join(problems))
    return clip


def load_clips(folder: str | Path) -> dict[str, dict]:
    clips: dict[str, dict] = {}
    for p in sorted(Path(folder).glob("*.json")):
        c = load_clip(p)
        if c["clip_id"] in clips:
            raise ValueError(f"duplicate clip_id {c['clip_id']}")
        clips[c["clip_id"]] = c
    return clips


def events_by_id(clip: dict) -> dict[str, dict]:
    return {e["id"]: e for e in clip["events"]}


def validate_clip(c) -> list[str]:
    """Return a list of problems (empty means the clip file is usable)."""
    errs: list[str] = []
    if not isinstance(c, dict):
        return ["clip must be a JSON object"]
    if c.get("schema") != CLIP_SCHEMA:
        errs.append(f"schema must be {CLIP_SCHEMA!r}")
    if c.get("synthetic") is not True:
        errs.append('"synthetic" must be true (never put real or third-party clips in this repo)')
    if not isinstance(c.get("clip_id"), str) or not c.get("clip_id"):
        errs.append("clip_id missing")
    fps = c.get("fps")
    if not isinstance(fps, (int, float)) or isinstance(fps, bool) or fps <= 0:
        errs.append("fps must be a positive number")
    dur = c.get("duration_s")
    if not isinstance(dur, (int, float)) or isinstance(dur, bool) or dur <= 0:
        errs.append("duration_s must be a positive number")
        dur = None
    events = c.get("events")
    if not isinstance(events, list) or not events:
        errs.append("events must be a non-empty list")
        return errs
    ids: set[str] = set()
    for e in events:
        if not isinstance(e, dict):
            errs.append("each event must be an object")
            continue
        eid = e.get("id")
        if not isinstance(eid, str) or not eid:
            errs.append("event without id")
            continue
        if eid in ids:
            errs.append(f"duplicate event id {eid}")
        ids.add(eid)
        if e.get("kind") not in KINDS:
            errs.append(f"{eid}: kind must be one of {sorted(KINDS)}")
        s, en = e.get("start"), e.get("end")
        if not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (s, en)):
            errs.append(f"{eid}: start and end must be numbers")
            continue
        if s < 0 or en < s:
            errs.append(f"{eid}: need 0 <= start <= end")
        if dur is not None and en > dur + 1e-9:
            errs.append(f"{eid}: ends after the clip ({en} > {dur})")
    for e in events:
        if not isinstance(e, dict) or "id" not in e:
            continue
        refs = list(e.get("after", []))
        if e.get("caused_by"):
            refs.append(e["caused_by"])
        for r in refs:
            if r not in ids:
                errs.append(f"{e['id']}: refers to unknown event {r}")
            if r == e["id"]:
                errs.append(f"{e['id']}: refers to itself")
    es = c.get("end_state")
    if not isinstance(es, dict) or not isinstance(es.get("plausible"), bool) or not isinstance(es.get("t"), (int, float)):
        errs.append("end_state needs numeric t and boolean plausible")
    return errs
