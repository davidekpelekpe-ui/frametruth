"""Generate the synthetic clip fixtures, demo grades and a sample lab export.

Run:  python tools/make_fixtures.py            (writes into ./fixtures)
      python tools/make_fixtures.py --out DIR

Everything is invented. No video exists. The "expected" block in each clip is
written by hand here and is checked against the rubric engine in the tests, so
the engine and the author's intent have to agree.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from frametruth.rubric import DEFAULT_RUBRIC  # noqa: E402

CRIT = [c["id"] for c in DEFAULT_RUBRIC["criteria"]]


def ev(i, name, kind, start, end, **kw):
    d = {"id": i, "name": name, "kind": kind, "start": start, "end": end}
    d.update(kw)
    return d


def exp(first=None, crit=None, **overrides):
    c = {k: "pass" for k in CRIT}
    c.update(overrides)
    return {"first_error_t": first, "first_error_criterion": crit, "criteria": c}


def clip(cid, task, fps, dur, events, end_state, expected, tags, note):
    return {"schema": "frametruth.clip", "version": "1.0", "synthetic": True, "clip_id": cid,
            "task": task, "fps": fps, "duration_s": dur, "tags": tags, "note": note,
            "events": events, "end_state": end_state, "expected": expected}


def end(desc, t, plausible=True, visible=True):
    return {"description": desc, "t": t, "plausible": plausible, "visible": visible}


def door(cid, e3_start, tags, note, e2extra=None, e3extra=None, endst=None, expected=None, names=None):
    n = names or ("hand_reaches_handle", "hand_touches_handle", "door_swings_open")
    e2 = ev("e2", n[1], "contact", 1.4, 3.4, **(e2extra or {}))
    e3 = ev("e3", n[2], "state_change", e3_start, 3.5, caused_by="e2", after=["e1"], **(e3extra or {}))
    return clip(cid, "A hand opens a cabinet door.", 30, 6.0,
                [ev("e1", n[0], "motion", 0.4, 1.4), e2, e3],
                endst or end("door open", 5.5), expected or exp(), tags, note)


def drawer(cid, e3_start, tags, note, e3extra=None, endst=None, expected=None):
    return clip(cid, "A hand pulls a drawer open.", 24, 5.0,
                [ev("e1", "hand_grips_drawer_pull", "motion", 0.5, 1.0),
                 ev("e2", "fingers_contact_pull", "contact", 1.0, 3.0),
                 ev("e3", "drawer_slides_out", "state_change", e3_start, 3.1, caused_by="e2", after=["e1"], **(e3extra or {}))],
                endst or end("drawer open", 4.5), expected or exp(), tags, note)


def grasp(cid, lift_start, contact_end, tags, note, expected=None, endst=None):
    return clip(cid, "A robot gripper lifts a cup.", 30, 6.0,
                [ev("e1", "gripper_approaches_cup", "motion", 0.3, 1.6),
                 ev("e2", "fingers_contact_cup", "contact", 1.6, contact_end),
                 ev("e3", "cup_lifts", "state_change", lift_start, 4.4, caused_by="e2", after=["e1"], sustained=True)],
                endst or end("cup held above the table", 5.0), expected or exp(), tags, note)


def pour(cid, flow_start, tags, note, endst=None, expected=None):
    return clip(cid, "A bottle is tilted to pour water into a glass.", 30, 8.0,
                [ev("e1", "bottle_tilts", "motion", 0.8, 2.0),
                 ev("e2", "liquid_flows", "state_change", flow_start, 5.0, caused_by="e1", after=["e1"]),
                 ev("e3", "glass_fills", "state_change", 2.0, 5.5, caused_by="e2", after=["e2"])],
                endst or end("glass partly full", 7.0), expected or exp(), tags, note)


def place(cid, events, tags, note, endst=None, expected=None):
    return clip(cid, "A hand puts a mug on a shelf.", 60, 6.0, events,
                endst or end("mug resting on the shelf", 5.0), expected or exp(), tags, note)


def build_clips():
    c = []
    c.append(door("door_01", 1.7, ["baseline"], "Reach, touch, then the door swings."))
    c.append(door("door_02", 1.0, ["error"], "The door swings 0.4 s before the hand touches the handle.",
                  expected=exp(1.0, "state_after_cause", state_after_cause="fail")))
    c.append(door("door_03", 2.0, ["error", "tricky"], "The hand stays away from the handle the whole clip, yet the door opens.",
                  e2extra={"occurs": False},
                  expected=exp(2.0, "state_after_cause", state_after_cause="fail")))
    c.append(door("door_04", 1.7, ["tricky", "not_visible"], "The arm hides the handle. Contact cannot be seen, so the cause rule cannot be judged.",
                  e2extra={"visible": False},
                  expected=exp(state_after_cause="not_visible")))
    c.append(clip("door_05", "A hand opens a cabinet door.", 30, 6.0,
                  [ev("e1", "hand_moves_to_door_edge", "motion", 0.5, 1.2),
                   ev("e2", "palm_contacts_door", "contact", 1.2, 3.0),
                   ev("e3", "door_swings_open", "state_change", 1.4, 3.2, caused_by="e2", after=["e1"])],
                  end("door open", 5.5), exp(), ["tricky", "differs_from_original"],
                  "The original opened the door by the handle. This continuation pushes the edge with a palm. Different, still plausible, so it passes."))

    c.append(drawer("drawer_01", 1.3, ["baseline"], "Grip, contact, then the drawer slides out."))
    c.append(drawer("drawer_02", 0.6, ["error"], "The drawer slides out before the fingers reach the pull.",
                    expected=exp(0.6, "state_after_cause", state_after_cause="fail")))
    c.append(drawer("drawer_03", 1.3, ["error"], "The drawer ends up passing through the cabinet wall.",
                    endst=end("drawer passes through the cabinet wall", 4.0, plausible=False),
                    expected=exp(4.0, "end_state", end_state="fail")))
    c.append(drawer("drawer_04", 1.3, ["tricky", "not_visible"], "The drawer motion is cropped out of frame, so order and cause cannot be judged.",
                    e3extra={"visible": False},
                    expected=exp(event_order="not_visible", state_after_cause="not_visible")))

    c.append(grasp("grasp_01", 2.0, 4.5, ["baseline"], "Approach, grip, lift, and the cup stays held."))
    c.append(grasp("grasp_02", 1.2, 4.5, ["error"], "The cup rises while the gripper is still open and not touching it.",
                   expected=exp(1.2, "state_after_cause", state_after_cause="fail")))
    c.append(grasp("grasp_03", 2.0, 3.0, ["error", "tricky"], "The gripper lets go at 3.0 s but the cup keeps rising. First error is 0.3 s after release.",
                   expected=exp(3.3, "state_after_cause", state_after_cause="fail")))
    c.append(clip("grasp_04", "A robot gripper moves a cup.", 30, 6.0,
                  [ev("e1", "gripper_approaches_cup", "motion", 0.3, 1.4),
                   ev("e2", "finger_pushes_cup", "contact", 1.4, 2.8),
                   ev("e3", "cup_slides_across_table", "state_change", 1.5, 3.0, caused_by="e2", after=["e1"], sustained=True)],
                  end("cup rests at a new spot", 5.0), exp(), ["tricky", "differs_from_original"],
                  "The original lifted the cup. This one pushes it along the table. Different, still plausible, so it passes."))

    c.append(pour("pour_01", 1.5, ["baseline"], "Tilt, liquid flows, glass fills."))
    c.append(pour("pour_02", 0.5, ["error"], "Liquid flows 0.3 s before the bottle starts to tilt. Order and cause both fail at 0.5 s.",
                  expected=exp(0.5, "event_order", event_order="fail", state_after_cause="fail")))
    c.append(pour("pour_03", 1.5, ["error"], "The glass ends up with less water than it started with.",
                  endst=end("water level in the glass is lower than before", 7.0, plausible=False),
                  expected=exp(7.0, "end_state", end_state="fail")))

    base = [ev("e1", "hand_carries_mug", "motion", 0.2, 2.5),
            ev("e2", "mug_touches_shelf", "contact", 2.4, 3.0, caused_by=None) if False else ev("e2", "mug_touches_shelf", "contact", 2.4, 3.0, after=["e1"]),
            ev("e3", "hand_releases_mug", "motion", 3.0, 3.6, after=["e2"])]
    c.append(place("place_01", base, ["baseline"], "Carry, touch the shelf, release."))
    c.append(place("place_02", base, ["error"], "The mug hovers 5 cm above the shelf at the end.",
                   endst=end("mug hovers above the shelf", 4.8, plausible=False),
                   expected=exp(4.8, "end_state", end_state="fail")))
    c.append(place("place_03", [ev("e1", "hand_carries_mug", "motion", 1.0, 3.0),
                                ev("e2", "mug_appears_on_shelf", "state_change", 0.8, 0.9, after=["e1"])],
                   ["error", "tricky"], "The mug appears on the shelf 0.2 s before the hand starts carrying it.",
                   expected=exp(0.8, "event_order", event_order="fail")))
    c.append(place("place_04", base, ["tricky", "not_visible"], "The shelf is out of frame at the end, so the end state cannot be judged.",
                   endst=end("shelf not in view", 5.0, visible=False),
                   expected=exp(end_state="not_visible")))
    return c


def _answers(clip_, overrides):
    a = dict(clip_["expected"]["criteria"])
    a.update(overrides.get("answers", {}))
    return a


def _spans(clip_, jitter):
    out = []
    for e in clip_["events"]:
        if e.get("occurs", True) and e.get("visible", True):
            out.append({"name": e["name"], "start": round(e["start"] + jitter, 3), "end": round(e["end"] + jitter, 3)})
    return out


def demo_grades(clips, grader, graded_at, mistakes, jitter):
    items = []
    for c in clips:
        m = mistakes.get(c["clip_id"], {})
        first = c["expected"]["first_error_t"]
        if "first_error_t" in m:
            first = m["first_error_t"]
        items.append({"clip_id": c["clip_id"], "answers": _answers(c, m), "first_error_t": first,
                      "spans": _spans(c, jitter)})
    return {"schema": "frametruth.grades", "version": "1.0", "grader": grader, "graded_at": graded_at,
            "synthetic": True, "note": "SIMULATED grader for the demo. Not a real person's results.", "grades": items}


A_MISTAKES = {
    "door_04": {"answers": {"state_after_cause": "pass"}},                       # guessed
    "drawer_02": {"first_error_t": 0.7},                                          # 3 frames late at 24 fps
    "grasp_03": {"answers": {"state_after_cause": "pass"}, "first_error_t": None},  # missed
    "pour_03": {"answers": {"end_state": "not_visible"}, "first_error_t": None},     # over-flagged and missed
    "place_01": {"answers": {"end_state": "fail"}, "first_error_t": 5.0},        # false alarm
}
B_MISTAKES = {
    "door_03": {"answers": {"state_after_cause": "pass"}, "first_error_t": None},   # missed
    "drawer_04": {"answers": {"event_order": "pass"}},                              # guessed on one of two
    "grasp_03": {"first_error_t": 3.4},                                              # about 3 frames late
    "place_04": {"answers": {"end_state": "pass"}},                                 # guessed
    "door_02": {"first_error_t": 1.0},
}


def _lab_seg(i, label, s, e, track="tv1", fps=30):
    return {"id": i, "modality": "video", "media_id": "m_video", "track_id": track, "label": label,
            "object_id": "", "attributes": {}, "attributes_text": "", "notes": "", "evidence": "",
            "status": "draft", "type": "temporal_segment", "start_s": s, "end_s": e,
            "start_frame": round(s * fps), "end_frame": round(e * fps)}


def lab_export_sample(with_error=False):
    """A small export in the layout the Annotation Lab writes (schema_version 2.1)."""
    anns = [_lab_seg("s1", "hand_reaches_handle", 0.43, 1.43), _lab_seg("s2", "hand_touches_handle", 1.43, 3.43),
            _lab_seg("s3", "door_swings_open", 1.73, 3.53, "tv2"),
            {"id": "f1", "modality": "video", "media_id": "m_video", "track_id": None, "label": "object moves",
             "object_id": "door", "attributes": {}, "attributes_text": "", "notes": "", "evidence": "",
             "status": "draft", "frame": 60, "time_s": 2.0, "type": "frame_box",
             "x": 0.55, "y": 0.15, "width": 0.3, "height": 0.6}]
    if with_error:
        anns.append(_lab_seg("s4", "physical error", 1.0, 1.6))
    return {"schema": "dicesky.annotation-project", "schema_version": "2.1",
            "exported_at": "2026-12-24T12:00:00.000Z",
            "project": {"id": "demo", "name": "Synthetic demo: door", "type": "mixed", "status": "In progress"},
            "fps": 30, "labels": {"video": ["action", "contact", "object moves", "physical error", "other"]},
            "tracks": [{"id": "tv1", "modality": "video", "name": "Actions", "color": 0, "order": 0, "hidden": False, "locked": False},
                       {"id": "tv2", "modality": "video", "name": "Objects", "color": 1, "order": 1, "hidden": False, "locked": False}],
            "rubric": {"name": "Physical plausibility (video)", "version": 1,
                       "script": "# Rubric script. One rule per line.\nrubric \"Physical plausibility (video)\"\npass 70\n"},
            "annotations": anns, "audit": [], "reviews": [], "notes": [], "adjudications": [],
            "validation": {"errors": 0, "warnings": 0, "valid": True},
            "counts": {"annotations": len(anns), "frame_shapes": 1, "video_segments": len(anns) - 1}}


def write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=2, sort_keys=False)
        fh.write("\n")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fixtures"))
    out = os.path.abspath(ap.parse_args(argv).out)
    clips = build_clips()
    for c in clips:
        write(os.path.join(out, "clips", c["clip_id"] + ".json"), c)
    write(os.path.join(out, "rubric_default.json"), DEFAULT_RUBRIC)
    write(os.path.join(out, "grades_demo_a.json"), demo_grades(clips, "demo-grader-a", "2026-01-10T09:00:00", A_MISTAKES, 0.03))
    write(os.path.join(out, "grades_demo_b.json"), demo_grades(clips, "demo-grader-a", "2026-01-12T09:30:00", B_MISTAKES, -0.02))
    write(os.path.join(out, "lab_export_sample.json"), lab_export_sample())
    write(os.path.join(out, "lab_export_with_error.json"), lab_export_sample(with_error=True))
    print(f"wrote {len(clips)} clips to {out}")


if __name__ == "__main__":
    main()
