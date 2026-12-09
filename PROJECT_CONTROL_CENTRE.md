# Project Control Centre

**Objective:** ClippingCartelHQ: a multi-campaign, multi-creator clipping business. The system finds and edits
viral clips for each joined campaign; the owner approves, posts and submits them for payment.
Details: `docs/PROJECT_OVERVIEW.md`.

## Status (2026-12-07, verified unless marked)
- **Ready for you:** best Jason clip ("PROD ASKING OTHERS TO TAKE ACCOUNTABILITY") in Telegram, improved render.
  9 Jason clips await approval; 0 pressed so far.
- Engine: caption crash, loudness, webcam HUD, stream-title captions, phone shape (1080×1920, square pixels),
  swear masking all fixed and checked in preview. Caption completeness varies between runs (BUGS #14, mitigated).
- Pipeline: clip.yml hourly ✅, scout.yml daily ✅, Twitch ✅, Telegram ✅.
- Accounts: TikTok, Instagram, YouTube, X created + connected to Whop (owner-reported). Content Rewards account
  verification for submissions: unconfirmed. Buffer not connected. No automated publishing.
- Campaigns: JasonTheWeen live (gameplay only). TJR configured, **paused**: waiting for you to join + send its 4 files.
  Campaigns are kept separate (own template, tags, platforms, rules, records; tested). No earnings yet.

**2026-12-08:** viral engine live for long sources (several scored clips per video, tested on real footage);
`fit` template; Superpowers installed; Context7 configured (needs a free key). Audits: `docs/PROJECT_AUDIT.md`,
`docs/TOOLING_AUDIT.md`.

**2026-12-08 (2):** multi-format intelligence: 6 content categories, speech + audio + visual (scene change) signals,
penalties and evidence on every score, performance ledger (`state.clips`). Real VOD test: 5 moments scored 67-80.

## Modules
| Module | State |
|---|---|
| Discovery (scout) | ✅ |
| Sources (Twitch, VODs, links, files) | ✅ · YouTube ❌ on GitHub |
| Viral signals / clip detection | ✅ viewer signals + viral engine (heuristic scores, BUGS #15) |
| Video processing (split / full / fit) | ✅ |
| Captions | ✅ · hooks ❌ |
| QA filters + approval | ✅ |
| Publishing | ✅ built: auto-publish on Approve (direct APIs + Postiz); ⬜ accounts not connected yet (docs/SETUP_CHECKLIST.md) |
| Submission | ⚠️ Whop API route unproven → one-tap Telegram prompt |
| Analytics / revenue tracking | ✅ built (post URLs, views every 6 h, CPM estimate); no data yet |
| Orchestration | ✅ |
Map to code: `docs/TECHNICAL_ARCHITECTURE.md`.

## Priority
1. **First paid Jason clip** (you: approve → post → submit). 2. **TJR onboarding** (you: join + send files; Claude:
inspect, test, preview, keep paused). 3. Published-link capture. Details: `tasks/CURRENT_TASK.md`, `tasks/BACKLOG.md`.

## Integrations & infrastructure
Telegram bot @ClippingEngineerBot · Twitch Helix · Content Rewards (public list via r.jina.ai) · yt-dlp ·
GitHub Actions (public repo, free) · secrets: see `docs/SECURITY.md`. No server, no database, no paid services.

## Starting a Claude Code session
1. New session on the **My forks** environment with **jlord42/clip-engine** selected.
2. Say what you want in one sentence (e.g. "fix BUGS #1", "add campaign Tom Segura: <rules + link>").
3. Claude reads CLAUDE.md, then only the docs for that task. Finish with `/session-handover`.
One task per session keeps costs down.

## Skills (type the name)
`/project-status` health in 12 lines · `/project-audit` deep check (monthly) · `/feature-development` how to build
· `/bug-investigation` · `/test-and-validate` · `/review-change` · `/deployment-check` run + read the pipeline ·
`/documentation-update` · `/session-handover`.

## Agents (Claude calls them; you can ask by name)
project-architect · content-researcher · viral-trend-analyst · video-engineer · editing-quality-controller ·
publishing-specialist · growth-analyst · monetisation-analyst · infrastructure-engineer · code-reviewer
(roles in `.claude/agents/`).
