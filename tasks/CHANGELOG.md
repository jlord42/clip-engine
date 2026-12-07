# Changelog

User-visible changes, newest first. Routine "Update clip state" commits are omitted.

## 2026-12-07
- Each run logs a filter funnel (listed, duplicate, already done, below min_views, skip reasons, view buckets, categories).
- Preview runs can re-render chosen Twitch clip ids (`clip_ids` input) and keep the video, captions and metadata.
- Workflow falls back to apt ffmpeg when setup-ffmpeg's download source fails (it failed once on 2026-12-07).
- Fixed BUGS #1: Twitch clips are fetched page by page (913 found in a week instead of 20); runs send clips again.
- Each run logs Telegram activity (messages, presses, approvals, clips awaiting approval).
- Buttons on clips replaced by a redo now get a reply; button spinners stop.
- Security: guard covers `.env.*`, keys and credential files for read/write/shell; `permissions.deny` added;
  auto-approved commands narrowed to exact ones; history scanned (no secrets).
- Claude Code project setup: docs/, tasks/, .claude/ (agents, skills, rules, hooks), PROJECT_CONTROL_CENTRE.md.
- CLAUDE.md added.

## 2026-12-03
- TJR campaign removed (YouTube-only).

## 2026-12-02
- Templates: `split`, `full`, `auto`; per-link override.
- Paste links into Telegram; pick the campaign by button; unreadable links reported.
- Campaign finder (`scout.py`, daily); any video link or local file; posting checklist per campaign.
- Gameplay-only filters (Just Chatting, `min_motion`); whole-webcam detection; preview runs.
- Face matching to a reference photo; rounded glowing webcam card; Anton word-highlight captions.
- Split layout; whole-VOD clipping; ffmpeg audio decode; 15 clips per run; hourly schedule.

## 2026-12-01
- v1: Twitch top clips → vertical captioned video → Telegram approval. YouTube most-replayed (PC only).
