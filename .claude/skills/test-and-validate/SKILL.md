---
name: test-and-validate
description: Run the right checks for a change - offline tests, a local render of a sample, and a real or preview workflow run - and report pass/fail honestly. Use after any code change.
---
1. Offline: `pip install -q -r requirements.txt` if needed, then `python test_clipper.py` (expects "all tests passed").
2. Syntax of changed files: `python -m py_compile <file>`.
3. Visual change: render a synthetic sample in the scratchpad (see the visual tests in session history or test_clipper.py's render test) and look at one frame.
4. Integration (Twitch/Telegram/download): dispatch `clip.yml` (preview_only for visual/filter changes) via `/deployment-check`.
5. Report each step as passed / failed (with the one relevant error line) / not run (why). Never claim a feature works without step 4 when it touches external services.
