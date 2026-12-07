---
name: project-audit
description: Full health audit of clip-engine - code vs docs drift, failing runs, stale bugs/backlog, dependency and workflow risks. Use occasionally (monthly or after big changes), not every session; /project-status is the cheap daily version.
---
1. `git status -sb`; `git log --oneline -15 | grep -v "Update clip state"`.
2. Last 10 runs of each workflow: `gh api "repos/jlord42/clip-engine/actions/workflows/clip.yml/runs?per_page=10" --jq '.workflow_runs[] | "\(.conclusion) \(.created_at)"'` (same for scout.yml). For failures, download that run's log zip and `grep -E "Traceback|##\[error\]|Sent [0-9]+ new|failed"` only.
3. Drift: compare function names in `docs/TECHNICAL_ARCHITECTURE.md` and `docs/CONTENT_PIPELINE.md` with `grep -n "^def " clipper.py`; campaigns.json keys with `docs/DATABASE_SCHEMA.md`.
4. `python test_clipper.py`.
5. Re-check each item in `tasks/BUGS.md` still applies; check pinned action SHAs and `opencv-python-headless<5`.
Output: a table (area · status · evidence) and at most 5 actions. Update `tasks/BUGS.md` / `BACKLOG.md` with new findings.
