# Project audit (2026-12-08)

## Works (verified on real footage or real runs)
- Hourly pipeline on GitHub Actions; daily campaign finder; Telegram approval with per-campaign checklists.
- Sources: Twitch clips (paginated), Twitch VOD viewer clips, pasted links, local files, any yt-dlp link,
  Twitch VODs through the viral engine (`vod_analysis: engine`), HLS sections fetched safely.
- Viral engine: 20 min of a real VOD → 2,259-word transcript → 4 distinct, sentence-aligned moments (score 75-77)
  rendered in 3 min 21 s (run 48042124374).
- Templates: `split` (creator webcam over gameplay/desktop), `full` (person fills frame), `fit` (whole frame);
  `auto` picks safely. All outputs 1080×1920, square pixels, -14 LUFS target, checked before sending.
- Captions: word-by-word, masked swearing, crash/empty-transcript handling; post captions from clean spoken lines.
- Multi-campaign: per-campaign config, pause, caps, facts, config check, separation test.
- Security: secret guard hook + deny rules, pinned actions, token redaction, SSRF guard.

## Partial
- Clip scoring is a heuristic: scores cluster (75-77 on real footage) → weak ranking until tuned with real results.
- Caption completeness varied between runs for one clip (BUGS #14, mitigated).
- Webcam edge detection misses faint edges (BUGS #12); needs the creator's face photo for split.
- Telegram: approve/reject only (no regenerate / edit caption / flag yet).

## Broken / blocked
- YouTube downloads from GitHub (bot check; not bypassed) → TJR needs campaign files, Kick, or a home machine.
- Kick: untested (a lookup via a reader proxy was blocked by the session's safety check; test with a real VOD link).
- Context7 needs a free key.

## Missing
- Published-URL capture, views/earnings ledger, learning from results.
- Telegram regenerate/edit/flag; publishing queue.
- Cross-platform duplicate detection; speaker diarisation for podcasts; burned-in subtitle detection (#11).

## Prioritised improvements
1. First paid submission (owner) + verify approval path.
2. TJR onboarding with its reference files (preview under the paused campaign: `link` + `campaign` inputs).
3. Published-link capture → views/earnings ledger (actuals only).
4. Telegram: regenerate / edit caption / flag.
5. Score tuning from real results; optional LLM scoring (owner approval, small cost).
6. Kick discovery test; YouTube via campaign files or a home runner.
