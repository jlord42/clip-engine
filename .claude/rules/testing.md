---
paths:
  - "test_clipper.py"
---
# Testing conventions
- One plain assert script, run with `python test_clipper.py`; must print "all tests passed". No network: fake `tg`/`requests` by monkeypatching `clipper` as the Telegram test does.
- Synthetic media only (ffmpeg lavfi sources, skimage sample images in the scratchpad); clean up files written inside the repo.
- New logic (parsers, branches, money/state handling) gets an assert. Visual output is checked by looking at a frame, then a preview run.
