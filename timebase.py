"""Time and frame conversion. Frames are zero-based: frame = floor(t * fps + 0.5)."""
from __future__ import annotations

import math
import re


def _check_fps(fps: float) -> None:
    if not isinstance(fps, (int, float)) or isinstance(fps, bool) or fps <= 0:
        raise ValueError(f"fps must be a positive number, got {fps!r}")


def frame_of(t: float, fps: float) -> int:
    """Nearest frame index for a time in seconds (half rounds up, never banker's rounding)."""
    _check_fps(fps)
    if t < 0:
        raise ValueError("time must be >= 0")
    return int(math.floor(t * fps + 0.5))


def time_of(frame: int, fps: float) -> float:
    _check_fps(fps)
    if frame < 0:
        raise ValueError("frame must be >= 0")
    return frame / fps


def frame_ms(fps: float) -> float:
    """Length of one frame in milliseconds."""
    _check_fps(fps)
    return 1000.0 / fps


def snap(t: float, fps: float) -> float:
    """Move a time onto the nearest frame boundary."""
    return time_of(frame_of(t, fps), fps)


def frames_between(t1: float, t2: float, fps: float) -> int:
    """Signed frame distance from t1 to t2 (positive when t2 is later)."""
    return frame_of(t2, fps) - frame_of(t1, fps)


_TS = re.compile(r"^\s*(?:(\d+):)?(\d{1,2}):(\d{1,2}(?:\.\d+)?)\s*$")
_SEC = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(?:s|sec|secs|seconds)?\s*$", re.I)


def parse_ts(text: str) -> float:
    """Parse '3.2', '3.2s', '0:03.2', '00:03.200' or '1:02:03' into seconds."""
    m = _TS.match(text)
    if m:
        h = int(m.group(1) or 0)
        mnt = int(m.group(2))
        sec = float(m.group(3))
        if sec >= 60 or (m.group(1) is not None and mnt >= 60):
            raise ValueError(f"bad timestamp: {text!r}")
        return h * 3600 + mnt * 60 + sec
    m = _SEC.match(text)
    if m:
        return float(m.group(1))
    raise ValueError(f"bad timestamp: {text!r}")


def fmt_ts(t: float) -> str:
    """Format seconds as mm:ss.mmm."""
    if t < 0:
        raise ValueError("time must be >= 0")
    total_ms = int(round(t * 1000))
    m, rem = divmod(total_ms, 60000)
    s, ms = divmod(rem, 1000)
    return f"{m:02d}:{s:02d}.{ms:03d}"
