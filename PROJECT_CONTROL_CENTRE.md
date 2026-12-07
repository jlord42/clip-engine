# Project Control Centre

**Objective:** ClippingCartelHQ: a multi-campaign, multi-creator clipping business. The system finds and edits
viral clips for each joined campaign; the owner approves, posts and submits them for payment.
Details: `docs/PROJECT_OVERVIEW.md`.

## Status (2026-12-07, verified unless marked)
- Engine: caption crash, loudness, webcam HUD and stream-title captions fixed; preview of 4 problem clips passed.
- Pipeline: clip.yml hourly ✅, scout.yml daily ✅, Twitch ✅, Telegram ✅. 7 clips await approval (none pressed yet).
- Accounts: TikTok, Instagram, YouTube, X created and connected to Whop (owner-reported). Buffer not connected;
  no automated publishing; no Content Rewards submission yet.
- Campaigns: 1 joined (JasonTheWeen, $9,000 pool, 700k approved views needed, gameplay only). TJR ($0.65/1K,
  $80k left) configured but paused: owner to join; footage source to confirm. No earnings yet.

## Modules
| Module | State |
|---|---|
| Discovery (scout) | ✅ |
| Sources (Twitch, VODs, links, files) | ✅ · YouTube ❌ on GitHub |
| Viral signals / clip detection | ✅ |
| Video processing (split / full) | ✅ |
| Captions | ✅ · hooks ❌ |
| QA filters + approval | ✅ |
| Publishing | manual (owner posts); Buffer not connected; APIs need audits |
| Analytics / revenue tracking | ❌ (next: published-link capture) |
| Orchestration | ✅ |
Map to code: `docs/TECHNICAL_ARCHITECTURE.md`.

## Priority
1. **First paid clip** (`tasks/CURRENT_TASK.md`). 2. Published-link capture. 3. Second campaign by config only.
Full roadmap: `tasks/BACKLOG.md`. Connection table: `docs/API_INTEGRATIONS.md`.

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
