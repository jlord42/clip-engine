# Project Control Centre

**Objective:** side income from paid clipping campaigns: the system finds and edits viral clips; the owner approves,
posts and submits them for payment. Details: `docs/PROJECT_OVERVIEW.md`.

## Status (2026-12-07, verified)
- Pipeline working: BUGS #1 fixed (913 Twitch clips found vs 20); normal run 47917441535 sent a new clip to Telegram.
- clip.yml hourly ✅, scout.yml daily ✅. 7 clips await approval; 0 Telegram button presses received since 2 Dec.
- Live campaign: JasonTheWeen ($9,000 pool, Twitch). Owner's social accounts: TikTok only so far. No earnings yet.

## Modules
| Module | State |
|---|---|
| Discovery (scout) | ✅ |
| Sources (Twitch, VODs, links, files) | ✅ · YouTube ❌ on GitHub |
| Viral signals / clip detection | ✅ |
| Video processing (split / full) | ✅ |
| Captions | ✅ · hooks ❌ |
| QA filters + approval | ✅ |
| Publishing | manual (Buffer) by choice |
| Analytics / revenue tracking | ❌ |
| Orchestration | ✅ |
Map to code: `docs/TECHNICAL_ARCHITECTURE.md`.

## Priority
**Milestone: first approved, published, payment-eligible clip** (`tasks/CURRENT_TASK.md`). Owner-side steps first;
no new features until it's done. Then: add Tom Segura / Jo Koy once joined; scout fit filter.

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
