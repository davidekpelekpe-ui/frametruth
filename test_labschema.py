import copy
import json
import os
from conftest import load, FIX
from frametruth.labschema import validate_lab_export, lab_spans, lab_first_error, lab_frame_shapes


def test_sample_export_is_valid():
    r = validate_lab_export(load("lab_export_sample.json"))
    assert r["errors"] == [] and r["n_annotations"] == 4


def test_spans_and_first_error():
    o = load("lab_export_with_error.json")
    assert len(lab_spans(o)) == 4
    assert lab_first_error(o) == 1.0
    assert lab_first_error(load("lab_export_sample.json")) is None


def test_frame_shapes_listed():
    s = lab_frame_shapes(load("lab_export_sample.json"))
    assert s == [{"type": "frame_box", "label": "object moves", "frame": 60, "time_s": 2.0}]


def test_wrong_schema_and_missing_version():
    o = copy.deepcopy(load("lab_export_sample.json"))
    o["schema"] = "other"
    del o["schema_version"]
    errs = validate_lab_export(o)["errors"]
    assert any("schema must be" in e for e in errs) and any("schema_version missing" in e for e in errs)


def test_box_outside_picture_and_no_area():
    o = copy.deepcopy(load("lab_export_sample.json"))
    o["annotations"][3].update(x=0.9, width=0.3)
    assert any("outside the picture" in e for e in validate_lab_export(o)["errors"])
    o["annotations"][3].update(x=0.1, width=0)
    assert any("no area" in e for e in validate_lab_export(o)["errors"])


def test_polygon_rules():
    o = copy.deepcopy(load("lab_export_sample.json"))
    o["annotations"][3] = {"id": "p1", "type": "frame_polygon", "label": "object moves", "frame": 10, "points": [[0, 0], [1, 1]]}
    assert any("3 or more points" in e for e in validate_lab_export(o)["errors"])
    o["annotations"][3]["points"] = [[0, 0], [1, 0], [2, 1]]
    assert any("from 0 to 1" in e for e in validate_lab_export(o)["errors"])
    o["annotations"][3]["points"] = [[0.1, 0.1], [0.9, 0.1], [0.5, 0.9]]
    assert validate_lab_export(o)["errors"] == []


def test_frame_must_be_a_non_negative_integer():
    o = copy.deepcopy(load("lab_export_sample.json"))
    o["annotations"][3]["frame"] = -1
    assert any("frame must be" in e for e in validate_lab_export(o)["errors"])


def test_duplicate_ids_unknown_track_reversed_span_empty_label():
    o = copy.deepcopy(load("lab_export_sample.json"))
    o["annotations"][1]["id"] = "s1"
    o["annotations"][0]["track_id"] = "nope"
    o["annotations"][2].update(start_s=3.0, end_s=1.0)
    o["annotations"][3]["label"] = "  "
    text = " | ".join(validate_lab_export(o)["errors"])
    for want in ("duplicate annotation id s1", "does not exist", "0 <= start <= end", "label is empty"):
        assert want in text


def test_blocking_errors_in_export_become_a_warning():
    o = copy.deepcopy(load("lab_export_sample.json"))
    o["validation"] = {"errors": 3, "warnings": 0, "valid": False}
    assert any("blocking error" in w for w in validate_lab_export(o)["warnings"])


def test_unresolved_adjudications_warn():
    o = copy.deepcopy(load("lab_export_sample.json"))
    o["adjudications"] = [{"id": "j1", "status": "Open"}, {"id": "j2", "status": "Resolved"}]
    assert any("1 adjudication" in w for w in validate_lab_export(o)["warnings"])


def test_not_an_object():
    assert validate_lab_export([])["errors"] == ["export must be a JSON object"]


def test_legacy_flat_layout_still_reads():
    o = copy.deepcopy(load("lab_export_sample.json"))
    o["version"] = "2.0"; del o["schema_version"]
    o["annotations"] = [{"id": "a1", "kind": "seg", "track": "tv1", "label": "x", "start": 0.4, "end": 1.4}]
    assert validate_lab_export(o)["errors"] == [] and lab_spans(o)[0]["end"] == 1.4
