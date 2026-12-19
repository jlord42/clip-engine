# Changelog

User-visible changes, newest first. Routine "Update clip state" commits are omitted.

## 2026-12-09
- `publish-test` workflow: owner-triggered private test uploads (YouTube private, TikTok private) and sign-in
  checks (Instagram), results to Telegram; never public. TikTok default route = upload to inbox (owner taps Post).
- **Test mode** (default): every clip shows "TEST MODE"; YouTube/TikTok uploads private, Instagram/X held.
- Instagram now uses Instagram Login (graph.instagram.com, no Facebook Page); token renewed weekly into the private
  Supabase table `app_tokens`. `connections-check` workflow verifies each account without posting. X stats daily.
- **Publishing on approval** (`publisher.py`): Approve now queues the clip for every platform its campaign allows.
  Backends: direct YouTube Data API, Instagram Graph API, X API v2 (OAuth 1.0a), TikTok Content Posting API, and
  Postiz for all four; first connected one wins (direct first). Live links come back in Telegram and are stored.
  Unconnected platforms are reported as "not connected", never skipped silently. Retries 3× then reports once.
- **Private clip store:** finished clips go to a private Supabase bucket (checked private, 1-hour signed URLs only for
  Instagram, deleted after use / 7 days); without Supabase only the bot's Telegram copy (≤ 20 MB) is used.
  Preview runs no longer push .mp4 files to the public `previews` branch (5 old ones removed). Supabase project
  `clippingcartelhq` (free) + private bucket `clips` created; `storage-check` workflow tests it live.
- **Approval shows the distribution:** every clip lists Approve = publish to TikTok/Instagram/YouTube Shorts/X
  yes/no, the caption and the campaign's restrictions; approval publishes only to those platforms.
- **Telegram controls:** ✏️ Edit caption (reply with the new first line) and 🔁 Redo (same moment, next template).
- **Submission step** (`submit.py`): Whop API when configured, else a "📮 Submit now" message with a Submitted button.
- **Views + earnings:** stats every 6 h from YouTube/Instagram/X/TikTok APIs into `clips[key].views`; CPM estimate.
- Daily scout ranks campaigns by an opportunity score (pay, money left per clipper, fit with what the bot can
  make; UGC/app/logo/sound/repost campaigns marked poor fit), with the reasons in Telegram. `test_scout.py`.
- Review fixes: state saved after every upload (no double posts), Postiz outages retry instead of "not connected",
  platform rejections reported, 20-min publishing budget per run, redo kept until made, link replies still clip,
  clip store pruned (7 days / unneeded). Second review: a live Instagram/TikTok post is never uploaded again when
  its link lookup fails; network errors while waiting are retried, only real rejections give up; stats only for
  posts under 30 days (X reads cost money); finished records dropped after 45 days; Instagram direct needs the
  private store, else Postiz.
- `test_publish.py` (offline). Owner checklist: `docs/SETUP_CHECKLIST.md`.

## 2026-12-08
- Content categories with own weights, lengths and default templates; speech/audio/visual signals; penalties,
  evidence, confidence and `rule-based` basis on every score; repeat detection; `state.clips` performance ledger.
  Real VOD test: 5 moments, 67-80, 100 scene changes found (run 48065601007).
- Preview with an unknown campaign name now stops instead of using another campaign's rules.
- Viral-moment engine (`viral.py`): several distinct, scored, sentence-aligned clips per long source; scores and
  reasons shown in Telegram; `min_score` quality gate. Tested on 20 min of a real Twitch VOD.
- Templates: new `fit` (whole frame); `auto` = split only with a creator face photo, full on a big face, else fit.
- HLS sections fetched in Python (GitHub's static ffmpeg segfaulted), with SSRF/size guards.
- Preview any link under any campaign (even paused): workflow inputs `link` + `campaign`.
- Tooling: Superpowers installed and enabled; Context7 configured (needs a free key); docs/TOOLING_AUDIT.md,
  docs/PROJECT_AUDIT.md.

## 2026-12-07
- On-screen swearing masked (F******) by default (`mask_swears`).
- Captions: whisper no longer conditions on previous text; if the voice filter covers < 50% of a clip it re-transcribes
  without it; an audible clip with no recognised words is retried next run instead of sent captionless. Each clip logs
  word count, coverage and audio level.
- Run log shows a `Status <campaign>` line per campaign; two-campaign separation test (template, tags, checklist, records).
- Strongest Jason clip (PROD ASKING OTHERS TO TAKE ACCOUNTABILITY) re-sent to Telegram in the improved render.
- Phone shape guaranteed: outputs had a non-square-pixel flag (SAR 10240:10239); now `setsar=1` (verified 1:1, 9:16
  on 2 real clips), and every clip is checked (1080×1920, square pixels, no part stretched/squashed > 2%) before sending.
- TJR campaign added to campaigns.json, paused until the owner joins and a downloadable source is confirmed.
- BUGS #3 fixed: caption crash retries without VAD, then sends without captions (clip ComfortablePiercingWaffle renders).
- BUGS #10 fixed: every clip normalised to -14 LUFS (measured -13.4…-15.5, was -11.7…-19.1).
- BUGS #2 mostly fixed: webcam borders chosen to make a 16:9/4:3 box; no more game HUD in the card (see #12).
- BUGS #9 fixed: stream-style titles replaced by the best clean spoken line, else the campaign's fallback caption.
- Split render no longer hangs on clips without audio.
- Multi-campaign basics: `active`, `max_per_run`, `language`, `fallback_caption`, campaign facts, config check.
- Owner milestone: ClippingCartelHQ accounts on TikTok, Instagram, YouTube, X created and connected to Whop.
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
