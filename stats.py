"""Small statistics helpers (stdlib only)."""
from __future__ import annotations

from collections import Counter
from statistics import median
from typing import Sequence


def cohen_kappa(a: Sequence, b: Sequence) -> float | None:
    """Cohen's kappa for two equal-length label lists. None if there is nothing to compare."""
    if len(a) != len(b):
        raise ValueError("label lists must have the same length")
    n = len(a)
    if n == 0:
        return None
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum((ca[k] / n) * (cb[k] / n) for k in set(ca) | set(cb))
    if pe >= 1.0:
        return 1.0 if po >= 1.0 else 0.0
    return (po - pe) / (1 - pe)


def tiou(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Temporal IoU of two (start, end) spans in seconds."""
    inter = max(0.0, min(a[1], b[1]) - max(a[0], b[0]))
    union = (a[1] - a[0]) + (b[1] - b[0]) - inter
    if union <= 0:
        return 1.0 if a == b else 0.0
    return inter / union


def f1_at(gold: list[dict], pred: list[dict], thr: float) -> dict:
    """Greedy one-to-one matching by name; a match needs tIoU >= thr."""
    used: set[int] = set()
    tp = 0
    for g in gold:
        best, best_i = 0.0, None
        for i, p in enumerate(pred):
            if i in used or p["name"] != g["name"]:
                continue
            v = tiou((g["start"], g["end"]), (p["start"], p["end"]))
            if v > best:
                best, best_i = v, i
        if best_i is not None and best >= thr:
            used.add(best_i)
            tp += 1
    fp, fn = len(pred) - tp, len(gold) - tp
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": prec, "recall": rec, "f1": f1}


def med(values: Sequence[float]) -> float | None:
    return float(median(values)) if values else None
