import json
import os
import subprocess
import sys
from conftest import ROOT, FIX


def run(*args, ok=(0,)):
    p = subprocess.run([sys.executable, "-m", "frametruth", *args], cwd=ROOT, capture_output=True, text=True)
    assert p.returncode in ok, (p.returncode, p.stdout, p.stderr)
    return p


def f(name):
    return os.path.join(FIX, name)


def test_validate_each_file_kind():
    for name in ("lab_export_sample.json", "grades_demo_a.json", "rubric_default.json", "clips/door_01.json"):
        assert "OK" in run("validate", f(name)).stdout


def test_validate_fails_with_exit_1_on_a_bad_file(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"schema": "frametruth.clip", "clip_id": "x"}))
    p = run("validate", str(bad), ok=(1,))
    assert "ERROR" in p.stdout


def test_gold_prints_the_verdict():
    out = run("gold", f("clips/door_02.json")).stdout
    assert "state_after_cause" in out and "fail" in out


def test_score_json_matches_library():
    p = run("score", "--clips", f("clips"), "--grades", f("grades_demo_a.json"), "--json")
    assert json.loads(p.stdout)["summary"]["n_clips"] == 20


def test_score_text_report_mentions_guess_rate():
    assert "guess" in run("score", "--clips", f("clips"), "--grades", f("grades_demo_a.json")).stdout.lower()


def test_selfcheck_cli():
    out = run("selfcheck", "--a", f("grades_demo_a.json"), "--b", f("grades_demo_b.json"), "--clips", f("clips")).stdout
    assert "88.3%" in out and "0.673" in out


def test_report_writes_a_markdown_file(tmp_path):
    out = tmp_path / "r.md"
    run("report", "--clips", f("clips"), "--grades", f("grades_demo_a.json"), "--b", f("grades_demo_b.json"), "--out", str(out), "--title", "T")
    text = out.read_text(encoding="utf-8")
    assert text.startswith("# T") and "synthetic" in text.lower()


def test_lab2grade_round_trip_to_a_valid_grades_file(tmp_path):
    p = run("lab2grade", f("lab_export_with_error.json"), "--clip", "door_02", "--grader", "me",
            "--answers", "event_order=pass", "state_after_cause=fail", "end_state=pass")
    g = json.loads(p.stdout)
    assert g["grades"][0]["first_error_t"] == 1.0
    out = tmp_path / "g.json"
    out.write_text(p.stdout)
    assert "OK" in run("validate", str(out)).stdout


def test_lab2grade_rejects_a_broken_export(tmp_path):
    bad = tmp_path / "e.json"
    bad.write_text(json.dumps({"schema": "dicesky.annotation-project"}))
    run("lab2grade", str(bad), "--clip", "x", "--grader", "me", "--answers", "event_order=pass", ok=(1,))
