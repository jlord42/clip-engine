---
name: bug-investigation
description: Diagnose a clip-engine bug from a symptom (no clips sent, a clip skipped, wrong crop, Telegram not responding, workflow failing). Use when something is not working.
---
1. Get evidence, not whole logs: dispatch or pick the run, download its log zip to the scratchpad,
   `grep -E "Traceback|##\[error\]|Skipped|failed|Sent [0-9]+ new|webcam|Link failed"`.
2. For visual/filter bugs: run a preview run (`/deployment-check`) and inspect `previews` images (`editing-quality-controller` agent).
3. Reproduce locally with a minimal input (synthetic ffmpeg video, fake `tg`/`requests` as in `test_clipper.py`). Note: Twitch, Telegram and YouTube are unreachable from cloud sessions.
4. Find the root cause in the shared function; `grep -n` its callers before fixing.
5. Add a failing assert to `test_clipper.py`, fix, re-run tests, verify with a real run.
6. Update `tasks/BUGS.md` (remove fixed, add found) and `tasks/CHANGELOG.md`.
