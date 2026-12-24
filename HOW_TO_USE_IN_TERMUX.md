# Use it in Termux (phone only)

```bash
pkg update -y && pkg install -y python git
git clone https://github.com/<your-username>/frametruth.git
cd frametruth
python -m pip install pytest
python -m pytest -q          # 67 passed
python -m frametruth score --clips fixtures/clips --grades fixtures/grades_demo_a.json
```

## Grade the 20 synthetic clips yourself
1. Read `fixtures/clips/door_02.json`. It is an event log, not a video: each event has a start, end and cause.
2. Copy `fixtures/grades_demo_a.json` to `mine_pass1.json`. Change `grader`, `graded_at` (ISO 8601, for example `2026-12-26T09:00:00`) and the answers. Use `pass`, `fail` or `not_visible`.
3. `python -m frametruth validate mine_pass1.json`
4. `python -m frametruth score --clips fixtures/clips --grades mine_pass1.json`
5. Wait **48 hours**. Grade the same clips again into `mine_pass2.json` without looking at pass 1.
6. `python -m frametruth selfcheck --a mine_pass1.json --b mine_pass2.json --clips fixtures/clips`

Put the result in `docs/CASE_STUDY_TEMPLATE.md` format. Report your real numbers, including the bad ones.

## Free text in answers
Never put an API key, token or password in any file in this repository. `.gitignore` ignores `.env` files, and a test scans the repo for key-like strings.
