import copy
import os
import pytest
from conftest import FIX, load
from frametruth.clip import load_clips
from frametruth.scoring import score_all, score_grade, validate_grades
from frametruth.selfcheck import selfcheck
from frametruth.rubric import evaluate

CLIPS = load_clips(os.path.join(FIX, "clips"))


def test_demo_a_headline_numbers():
    s = score_all(CLIPS, load("grades_demo_a.json"))["summary"]
    assert s["n_clips"] == 20 and s["n_criteria"] == 60
    assert s["accuracy"] == pytest.approx(0.9333, abs=1e-3)
    assert s["guess_rate"] == pytest.approx(0.25)
    assert s["first_error"]["hit_rate"] == pytest.approx(0.7)
    assert s["first_error"]["missed"] == 2 and s["first_error"]["false_alarms"] == 1


def test_a_grader_who_copies_the_engine_scores_perfectly():
    grades = {"schema": "frametruth.grades", "grader": "oracle", "grades": []}
    for cid, c in CLIPS.items():
        g = evaluate(c)
        grades["grades"].append({"clip_id": cid, "answers": {k: v["outcome"] for k, v in g["criteria"].items()},
                                 "first_error_t": g["first_error"]["t"] if g["first_error"] else None, "spans": []})
    s = score_all(CLIPS, grades)["summary"]
    assert s["accuracy"] == 1.0 and s["guess_rate"] == 0.0
    assert s["first_error"]["missed"] == 0 and s["first_error"]["false_alarms"] == 0


def test_guessing_on_a_not_visible_item_is_counted_as_a_guess():
    c = next(c for c in CLIPS.values() if "not_visible" in c["expected"]["criteria"].values())
    gold = evaluate(c)
    answers = {k: ("pass" if v["outcome"] == "not_visible" else v["outcome"]) for k, v in gold["criteria"].items()}
    row = score_grade(c, {"clip_id": c["clip_id"], "answers": answers, "first_error_t": None, "spans": []})
    assert any(x["status"] == "guessed" for x in row["criteria"])


def test_first_error_inside_tolerance_is_a_hit_and_outside_is_not():
    cid = "door_02"
    base = {"clip_id": cid, "answers": {"event_order": "pass", "state_after_cause": "fail", "end_state": "pass"}, "spans": []}
    near = score_grade(CLIPS[cid], dict(base, first_error_t=1.0 + 2 / 30), tol_frames=2)
    far = score_grade(CLIPS[cid], dict(base, first_error_t=1.0 + 6 / 30), tol_frames=2)
    assert near["first_error"]["status"] == "hit"
    assert far["first_error"]["status"] != "hit"


def test_grade_file_validation():
    assert validate_grades(load("grades_demo_a.json")) == []
    bad = copy.deepcopy(load("grades_demo_a.json"))
    bad["grades"][0]["answers"]["end_state"] = "maybe"
    bad["grades"][1]["first_error_t"] = -3
    bad["grades"].append(copy.deepcopy(bad["grades"][2]))
    errs = validate_grades(bad)
    assert any("maybe" in e for e in errs)
    assert any("first_error_t" in e for e in errs)
    assert any("graded twice" in e for e in errs)


def test_unknown_clips_are_reported_not_scored():
    g = copy.deepcopy(load("grades_demo_a.json"))
    g["grades"][0]["clip_id"] = "ghost_99"
    assert score_all(CLIPS, g)["unknown_clips"] == ["ghost_99"]


def test_selfcheck_demo_numbers():
    r = selfcheck(load("grades_demo_a.json"), load("grades_demo_b.json"), CLIPS)
    assert r["percent_agreement"] == pytest.approx(0.8833, abs=1e-3)
    assert r["kappa"] == pytest.approx(0.673, abs=1e-3)
    assert r["first_error"]["presence_flips"] == 4
    assert r["gap_hours"] >= 48 and r["notes"] == []


def test_selfcheck_warns_when_passes_are_too_close():
    a, b = load("grades_demo_a.json"), copy.deepcopy(load("grades_demo_b.json"))
    b["graded_at"] = "2026-01-10T12:00:00"
    assert any("hours between" in n for n in selfcheck(a, b)["notes"])


def test_selfcheck_warns_on_few_clips_and_missing_dates():
    a, b = copy.deepcopy(load("grades_demo_a.json")), copy.deepcopy(load("grades_demo_b.json"))
    a["grades"], b["grades"] = a["grades"][:3], b["grades"][:3]
    a["graded_at"] = None
    notes = " ".join(selfcheck(a, b)["notes"])
    assert "only 3 clips" in notes and "graded_at is missing" in notes


def test_selfcheck_identical_passes_are_perfect():
    a = load("grades_demo_a.json")
    r = selfcheck(a, a, CLIPS)
    assert r["percent_agreement"] == 1.0 and r["kappa"] == 1.0 and r["first_error"]["max_drift_ms"] == 0
