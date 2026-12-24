import copy
import os
import pytest
from conftest import FIX, load
from frametruth.clip import load_clips, validate_clip
from frametruth.rubric import evaluate, validate_rubric, DEFAULT_RUBRIC


def test_twenty_synthetic_clips_all_valid():
    clips = load_clips(os.path.join(FIX, "clips"))
    assert len(clips) == 20
    for cid, c in clips.items():
        assert validate_clip(c) == [], cid
        assert c["synthetic"] is True


def test_real_clips_are_refused():
    c = copy.deepcopy(load_clips(os.path.join(FIX, "clips"))["door_01"])
    c["synthetic"] = False
    assert any("synthetic" in e for e in validate_clip(c))


def test_clip_errors_are_specific():
    c = copy.deepcopy(load_clips(os.path.join(FIX, "clips"))["door_01"])
    c["events"][0]["end"] = 99
    c["events"][2]["caused_by"] = "nope"
    errs = validate_clip(c)
    assert any("ends after the clip" in e for e in errs)
    assert any("unknown event nope" in e for e in errs)


def test_default_rubric_valid():
    assert validate_rubric(DEFAULT_RUBRIC) == []
    assert validate_rubric(load("rubric_default.json")) == []


def test_engine_agrees_with_hand_written_expectations_for_every_clip():
    clips = load_clips(os.path.join(FIX, "clips"))
    for cid, c in clips.items():
        got = evaluate(c)
        exp = c["expected"]
        assert {k: v["outcome"] for k, v in got["criteria"].items()} == exp["criteria"], cid
        fe = got["first_error"]
        if exp["first_error_t"] is None:
            assert fe is None, cid
        else:
            assert fe["t"] == pytest.approx(exp["first_error_t"]), cid


def test_cause_after_effect_fails_at_the_effect_start():
    c = load_clips(os.path.join(FIX, "clips"))["door_02"]
    r = evaluate(c)
    assert r["criteria"]["state_after_cause"]["outcome"] == "fail"
    assert r["criteria"]["state_after_cause"]["error_t"] == pytest.approx(1.0)


def test_not_visible_is_never_a_pass_or_a_fail():
    clips = load_clips(os.path.join(FIX, "clips"))
    nv = [c for c in clips.values() if "not_visible" in c["expected"]["criteria"].values()]
    assert nv, "fixtures should include not_visible cases"
    for c in nv:
        got = evaluate(c)
        assert "not_visible" in {v["outcome"] for v in got["criteria"].values()}
        assert got["coverage"] < 1.0


def test_perfect_clip_scores_one():
    r = evaluate(load_clips(os.path.join(FIX, "clips"))["door_01"])
    assert r["score"] == 1.0 and r["coverage"] == 1.0 and r["first_error"] is None
