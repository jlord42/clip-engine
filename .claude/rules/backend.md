---
paths:
  - "clipper.py"
  - "scout.py"
  - "requirements.txt"
---
# Python pipeline conventions
- Standard library + `requests` at import time; heavy libs (`cv2`, `numpy`, `faster_whisper`) imported inside functions, so `scout.py` runs with only `requests`.
- External commands go through `run()` (raises with the tail of stderr). Telegram through `tg()`.
- Skips that will never succeed raise `NotUsable` (marked seen); anything else is retried once via `state["failed"]`.
- Save state after every clip/update (`save_state`), never only at the end.
- Strip the bot token from any printed error: `str(e).replace(TG_TOKEN or '\0', '***')`.
- Config defaults live at the `campaign.get(key, default)` call site; document new keys in README + docs/DATABASE_SCHEMA.md.
