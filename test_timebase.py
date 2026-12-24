import pytest
from frametruth.timebase import frame_of, time_of, frame_ms, snap, frames_between, parse_ts, fmt_ts


def test_frame_of_half_rounds_up():
    assert frame_of(0.5 / 30, 30) == 1        # exactly half a frame goes up
    assert frame_of(1.0, 30) == 30


def test_time_and_frame_round_trip():
    for fps in (24, 25, 30, 60):
        for f in (0, 1, 7, 100):
            assert frame_of(time_of(f, fps), fps) == f


def test_frame_ms_60_fps():
    assert round(frame_ms(60), 3) == 16.667


def test_snap_lands_on_a_frame():
    assert snap(1.016, 30) == pytest.approx(1.0)


def test_frames_between():
    assert frames_between(1, 2, 30) == 30


@pytest.mark.parametrize("bad", [0, -1, True, "30", None])
def test_bad_fps_rejected(bad):
    with pytest.raises(ValueError):
        frame_of(1.0, bad)


def test_negative_time_rejected():
    with pytest.raises(ValueError):
        frame_of(-0.1, 30)


@pytest.mark.parametrize("text,want", [("1:05.5", 65.5), ("2.5 s", 2.5), ("0:00:03", 3.0), ("7", 7.0)])
def test_parse_ts(text, want):
    assert parse_ts(text) == pytest.approx(want)


def test_parse_ts_rejects_garbage():
    with pytest.raises(ValueError):
        parse_ts("soon")


def test_fmt_ts():
    assert fmt_ts(65.5) == "01:05.500"
