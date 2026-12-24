"""Command line: validate | gold | score | selfcheck | report | lab2grade."""
from __future__ import annotations

import argparse
import json
import sys

from . import clip as clipmod
from . import labschema, scoring
from .report import build_report
from .rubric import DEFAULT_RUBRIC, OUTCOMES, evaluate, validate_rubric
from .selfcheck import selfcheck
from .timebase import fmt_ts


def _load_rubric(path):
    if not path:
        return DEFAULT_RUBRIC
    r = clipmod.load_json(path)
    bad = validate_rubric(r)
    if bad:
        raise SystemExit("rubric problems: " + "; ".join(bad))
    return r


def _load_grades(path):
    g = clipmod.load_json(path)
    bad = scoring.validate_grades(g)
    if bad:
        raise SystemExit(f"{path}: " + "; ".join(bad))
    return g


def cmd_validate(a) -> int:
    obj = clipmod.load_json(a.file)
    schema = obj.get("schema") if isinstance(obj, dict) else None
    if schema == labschema.SCHEMA:
        res = labschema.validate_lab_export(obj)
        errs, warns = res["errors"], res["warnings"]
        kind = f"lab export ({res['n_annotations']} annotations)"
    elif schema == clipmod.CLIP_SCHEMA:
        errs, warns, kind = clipmod.validate_clip(obj), [], "clip"
    elif schema == "frametruth.rubric":
        errs, warns, kind = validate_rubric(obj), [], "rubric"
    elif schema == scoring.GRADES_SCHEMA:
        errs, warns, kind = scoring.validate_grades(obj), [], "grades"
    else:
        errs, warns, kind = [f"unknown schema {schema!r}"], [], "file"
    print(f"{a.file}: {kind}")
    for e in errs:
        print(f"  ERROR   {e}")
    for w in warns:
        print(f"  warning {w}")
    print("  OK" if not errs else f"  {len(errs)} error(s)")
    return 1 if errs else 0


def cmd_gold(a) -> int:
    c = clipmod.load_clip(a.file)
    res = evaluate(c, _load_rubric(a.rubric))
    if a.json:
        print(json.dumps(res, indent=2))
        return 0
    print(f"{c['clip_id']}  ({c['task']})")
    for k, v in res["criteria"].items():
        extra = f"  at {fmt_ts(v['error_t'])}" if v["error_t"] is not None else ""
        print(f"  {k:<18} {v['outcome']:<12}{extra}  {v['reason']}")
    fe = res["first_error"]
    print("  first error:", "none" if not fe else f"{fmt_ts(fe['t'])} (frame {fe['frame']}) {fe['criterion']}")
    print("  score:", "n/a" if res["score"] is None else f"{res['score']:.2f}", f" coverage: {res['coverage']:.2f}")
    return 0


def _score(a):
    return scoring.score_all(clipmod.load_clips(a.clips), _load_grades(a.grades), _load_rubric(a.rubric), a.tol_frames)


def cmd_score(a) -> int:
    res = _score(a)
    if a.json:
        print(json.dumps(res, indent=2))
    else:
        print(build_report(res, title="frametruth score"))
    if res["unknown_clips"]:
        print("unknown clips ignored:", ", ".join(res["unknown_clips"]), file=sys.stderr)
    return 0


def cmd_selfcheck(a) -> int:
    clips = clipmod.load_clips(a.clips) if a.clips else None
    res = selfcheck(_load_grades(a.a), _load_grades(a.b), clips)
    if a.json:
        print(json.dumps(res, indent=2))
        return 0
    print(f"clips compared: {res['n_clips']}   labels: {res['n_labels']}")
    pa, k = res["percent_agreement"], res["kappa"]
    print("percent agreement:", "n/a" if pa is None else f"{pa * 100:.1f}%")
    print("cohen kappa:", "n/a" if k is None else f"{k:.3f}")
    fe = res["first_error"]
    print("median first-error drift (ms):", fe["median_drift_ms"], " max:", fe["max_drift_ms"], " presence flips:", fe["presence_flips"])
    for n in res["notes"]:
        print("note:", n)
    return 0


def cmd_report(a) -> int:
    scored = _score(a)
    check = None
    if a.b:
        check = selfcheck(_load_grades(a.grades), _load_grades(a.b), clipmod.load_clips(a.clips))
    text = build_report(scored, check, title=a.title)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print("wrote", a.out)
    else:
        print(text)
    return 0


def cmd_lab2grade(a) -> int:
    lab = clipmod.load_json(a.file)
    res = labschema.validate_lab_export(lab)
    if res["errors"]:
        print("the lab export has errors; fix them first:", file=sys.stderr)
        for e in res["errors"]:
            print("  ", e, file=sys.stderr)
        return 1
    answers = {}
    for pair in a.answers or []:
        k, _, v = pair.partition("=")
        if v not in OUTCOMES:
            raise SystemExit(f"answer {pair!r}: value must be one of {OUTCOMES}")
        answers[k] = v
    if not answers:
        raise SystemExit("give at least one --answers criterion=outcome")
    out = {"schema": scoring.GRADES_SCHEMA, "version": "1.0", "grader": a.grader,
           "graded_at": a.graded_at, "grades": [{
               "clip_id": a.clip, "answers": answers,
               "first_error_t": labschema.lab_first_error(lab, a.error_word),
               "spans": labschema.lab_spans(lab)}]}
    print(json.dumps(out, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="frametruth", description="QA for timestamped, rubric-based video grading (synthetic data only).")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("validate", help="check a clip, rubric, grades or lab export file")
    s.add_argument("file")
    s.set_defaults(fn=cmd_validate)

    s = sub.add_parser("gold", help="show the engine verdict for one clip")
    s.add_argument("file")
    s.add_argument("--rubric")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_gold)

    def common(sp):
        sp.add_argument("--clips", required=True, help="folder of clip files")
        sp.add_argument("--grades", required=True, help="grades file")
        sp.add_argument("--rubric")
        sp.add_argument("--tol-frames", type=int, default=2)

    s = sub.add_parser("score", help="score a grader against the engine")
    common(s)
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_score)

    s = sub.add_parser("selfcheck", help="compare two passes by the same grader")
    s.add_argument("--a", required=True)
    s.add_argument("--b", required=True)
    s.add_argument("--clips")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_selfcheck)

    s = sub.add_parser("report", help="write a markdown report")
    common(s)
    s.add_argument("--b", help="second pass, adds the self-consistency section")
    s.add_argument("--out")
    s.add_argument("--title", default="frametruth report")
    s.set_defaults(fn=cmd_report)

    s = sub.add_parser("lab2grade", help="turn an Annotation Lab export into a grades file")
    s.add_argument("file")
    s.add_argument("--clip", required=True)
    s.add_argument("--grader", required=True)
    s.add_argument("--graded-at", dest="graded_at")
    s.add_argument("--answers", nargs="+", help="criterion=outcome pairs")
    s.add_argument("--error-word", default="error", help="label word that marks the first error")
    s.set_defaults(fn=cmd_lab2grade)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.fn(args)
    except (ValueError, FileNotFoundError, json.JSONDecodeError) as e:
        print("error:", e, file=sys.stderr)
        return 2
