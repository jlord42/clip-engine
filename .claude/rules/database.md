---
paths:
  - "state.json"
  - "campaigns.json"
---
# State and config files (the project's only data store)
- `state.json` is written hourly by the workflow: `git pull --rebase` before editing; edit with a script, never by hand-retyping.
- Only clear `seen`/`pending`/`failed` to redo clips; never clear `done` or change `tg_offset` without the owner's OK.
- Schema: docs/DATABASE_SCHEMA.md. Keep old keys readable (use `.get` with defaults) when adding fields.
- `campaigns.json` must stay valid JSON (`python -c "import json;json.load(open('campaigns.json'))"`). Removing a campaign needs the owner's OK.
