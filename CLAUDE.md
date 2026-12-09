# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

**Purpose:** clipping bot for paid clipping campaigns. Finds viral moments, renders 9:16 captioned clips, sends them
to the owner's Telegram for approval. Status and priorities: `PROJECT_CONTROL_CENTRE.md`.

**Owner:** new to coding. End every reply with short, plain next steps and the links they need.

**Stack:** Python 3.12, ffmpeg, yt-dlp, faster-whisper, OpenCV 4.x, Telegram Bot API, Twitch Helix, GitHub Actions.
No web app, no database (state = `state.json`).

**Structure:** `clipper.py` (pipeline) · `publisher.py` (publish approved clips, clip store, stats) · `submit.py` (campaign submission) · `scout.py` (campaign finder) · `campaigns.json` (per-campaign config) ·
`state.json` (committed by the workflow) · `test_clipper.py` · `.github/workflows/` · `docs/` · `tasks/`.

## Commands
- Tests: `python test_clipper.py` (~60 s, needs ffmpeg + requirements.txt), `python test_viral.py`, `python test_publish.py` and `python test_scout.py` (pure logic, offline). Live checks (no posting): `storage-check` and `connections-check` workflows. Publishing is in test mode unless the repo variable `PUBLISH_MODE=live` (owner only). No linter/formatter.
- Real/preview run: `/deployment-check` skill (dispatch `clip.yml`, optional `preview_only`, read logs).

## Approved tooling (verified; details in docs/TOOLING_AUDIT.md)
- Plugins: superpowers (TDD, systematic-debugging, verification-before-completion), code-review, security-guidance.
- Context7 MCP (`.mcp.json`) for current library docs: needs a free API key before use.
- Python: ffmpeg, yt-dlp, faster-whisper, opencv-python-headless<5, numpy, requests. Viral engine: `viral.py`.
- Publishing: official APIs (YouTube Data v3, Instagram Graph, X v2, TikTok Content Posting) + Postiz public API, all via `requests` (no SDKs). Owner setup: `docs/SETUP_CHECKLIST.md`.
- Don't add dependencies without an entry in TOOLING_AUDIT.md.

## Read only what the task needs
- How a clip is made → `docs/CONTENT_PIPELINE.md` · module map + hard-won constraints → `docs/TECHNICAL_ARCHITECTURE.md`
- State/config fields → `docs/DATABASE_SCHEMA.md` · external APIs → `docs/API_INTEGRATIONS.md`
- Rights/terms → `docs/COMPLIANCE_AND_CONTENT_RIGHTS.md` · secrets → `docs/SECURITY.md`
- Work tracking → `tasks/CURRENT_TASK.md`, `tasks/BUGS.md`, `tasks/BACKLOG.md`, `tasks/DECISIONS.md`
- Don't read `state.json` or run logs whole: query them (`python -c`, `grep`).

## Every task
Name the module → read its doc → smallest change → `python test_clipper.py` → verify for real (dispatch a run or a
preview run) before calling it done → update `tasks/` (+ docs if behaviour changed). `/feature-development` has the details.

## Needs the owner's OK first
Spending money, posting content, logging into external accounts, clearing `done` in state.json, deleting campaigns,
changing secrets or making the repo private. Never work around platform protections (e.g. YouTube's bot check).

## Git
Work on `main` (single owner). `git pull --rebase` before committing: the workflow pushes `state.json` hourly.
Commit messages say what changed and why.

## Context
One task per session; start a fresh session for unrelated work. End with `/session-handover`.
Use subagents (`.claude/agents/`) for independent research or review, one at a time unless the work truly splits.
