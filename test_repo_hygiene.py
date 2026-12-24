import os
import re
from conftest import ROOT

SECRET = re.compile(r"(api[_-]?key|secret|token|password)\s*[:=]\s*['\"][A-Za-z0-9_\-]{12,}['\"]|-----BEGIN [A-Z ]*PRIVATE KEY|AKIA[0-9A-Z]{16}", re.I)


def _files():
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in (".git", "__pycache__", ".pytest_cache")]
        for n in files:
            yield os.path.join(d, n)


def test_no_secrets_in_the_repo():
    for p in _files():
        if p.endswith((".pyc",)):
            continue
        with open(p, encoding="utf-8", errors="ignore") as fh:
            assert not SECRET.search(fh.read()), p


def test_env_files_are_ignored():
    with open(os.path.join(ROOT, ".gitignore")) as fh:
        assert ".env" in fh.read()


def test_every_clip_fixture_is_marked_synthetic():
    import json
    d = os.path.join(ROOT, "fixtures", "clips")
    for n in os.listdir(d):
        assert json.load(open(os.path.join(d, n)))["synthetic"] is True


def test_no_video_files_are_committed():
    for p in _files():
        assert not p.lower().endswith((".mp4", ".mov", ".webm", ".mkv", ".avi")), p
