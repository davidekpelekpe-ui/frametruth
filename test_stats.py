import pytest
from frametruth.stats import cohen_kappa, tiou, f1_at, med


def test_kappa_perfect_and_chance():
    assert cohen_kappa(list("aabb"), list("aabb")) == 1.0
    assert cohen_kappa(list("abab"), list("aabb")) == pytest.approx(0.0)


def test_kappa_empty_and_mismatch():
    assert cohen_kappa([], []) is None
    with pytest.raises(ValueError):
        cohen_kappa(["a"], [])


def test_kappa_all_same_label():
    assert cohen_kappa(["a", "a"], ["a", "a"]) == 1.0


def test_tiou():
    assert tiou((0, 2), (1, 3)) == pytest.approx(1 / 3)
    assert tiou((0, 1), (2, 3)) == 0.0
    assert tiou((1, 1), (1, 1)) == 1.0


def test_f1_matches_by_name_and_threshold():
    gold = [{"name": "x", "start": 0, "end": 1}]
    assert f1_at(gold, [{"name": "x", "start": 0, "end": 1}], 0.5)["f1"] == 1.0
    assert f1_at(gold, [{"name": "y", "start": 0, "end": 1}], 0.5)["tp"] == 0
    assert f1_at(gold, [{"name": "x", "start": 0.9, "end": 1.9}], 0.5)["fn"] == 1


def test_f1_one_to_one():
    gold = [{"name": "x", "start": 0, "end": 1}]
    pred = [{"name": "x", "start": 0, "end": 1}, {"name": "x", "start": 0, "end": 1}]
    r = f1_at(gold, pred, 0.5)
    assert (r["tp"], r["fp"], r["fn"]) == (1, 1, 0)


def test_median():
    assert med([3, 1, 2]) == 2.0
    assert med([]) is None
