---
name: session-handover
description: Records the end-of-session handover in tasks/SESSION_HANDOVER.md (completed work, files changed, outstanding tasks, known bugs, decisions, tests, exact next action) and syncs tasks/. Use before ending any working session.
---
1. `git status -sb` and `git log --oneline` since the session started (skip "Update clip state").
2. Overwrite `tasks/SESSION_HANDOVER.md` (≤ 40 lines) with: date + title · Completed · Files changed · Tests performed
   (command + result; say "not run" honestly) · Outstanding tasks · Known bugs (refs to BUGS.md) · Decisions
   (also append them to `tasks/DECISIONS.md`) · Exact next development action (one concrete step, file + function).
3. Update `tasks/CURRENT_TASK.md`, `tasks/BUGS.md`, `tasks/BACKLOG.md`, `tasks/CHANGELOG.md` for anything that changed.
4. Update the Status/Priority lines in `PROJECT_CONTROL_CENTRE.md` if they changed.
5. Commit ("Session handover: <title>"), `git pull --rebase`, push. Tell the owner: start a fresh session for the next task.
