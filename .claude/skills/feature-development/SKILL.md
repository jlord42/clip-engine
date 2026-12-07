---
name: feature-development
description: The development procedure for any change to clip-engine (new source, template, filter, Telegram feature, workflow). Use when starting a feature or non-trivial fix.
---
1. **Module:** name it from the table in `docs/TECHNICAL_ARCHITECTURE.md`; read only that doc section and the functions involved.
2. **Objective:** one sentence + how it will be verified for real. If it crosses modules or changes state/config shape, ask the `project-architect` agent first.
3. **Dependencies:** `grep -n` every caller of functions you will change; check old `state.json`/`campaigns.json` still load.
4. **Change:** smallest diff; reuse helpers (`run`, `tg`, `peak_windows`, `moments`, `NotUsable`). Visual work → `video-engineer` agent; workflows → `infrastructure-engineer`.
5. **Test:** add asserts to `test_clipper.py` for new logic; run `python test_clipper.py`.
6. **Verify for real:** `/deployment-check` (preview run for anything visual or filter-related). Never call it done before this.
7. **Review** non-trivial diffs with `/review-change`.
8. **Record:** update the docs whose behaviour changed, `tasks/CHANGELOG.md`, `tasks/BUGS.md`/`BACKLOG.md`, `tasks/CURRENT_TASK.md`.
9. **Report:** what changed, how it was verified, what is still open, then the owner's plain next steps.
Needs the owner's OK: spending money, posting, external logins, destructive state edits (see CLAUDE.md).
