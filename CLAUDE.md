# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A clipping bot for paid clipping campaigns (Content Rewards / Whop, e.g. Reach campaigns). It finds the most-watched
moments of a campaign's source footage, renders 9:16 clips with burned-in captions, and sends them to the owner's
Telegram bot with Approve/Reject buttons. The owner posts approved clips by hand (via Buffer) and submits links on Whop.
The owner is new to coding: end replies with short, plain next steps and the links they need.

## Commands

- Tests (no network; need ffmpeg, numpy, opencv-python-headless<5): `python test_clipper.py`. It is one assert script;
  there are no individual test cases, so run the whole file.
- Real run: GitHub Actions, workflow `clip.yml` (hourly cron + manual). Trigger and read results from a cloud session:
  - `gh api -X POST repos/jlord42/clip-engine/actions/workflows/clip.yml/dispatches -f ref=main`
  - Preview run (renders, sends nothing, keeps state): add `-f "inputs[preview_only]=true"`. Preview images
    (`<key>.jpg` = source frame with face/webcam boxes + motion score, `<key>_final.jpg` = output) are force-pushed to
    the `previews` branch: `git clone --depth 1 -b previews https://github.com/jlord42/clip-engine`.
  - Logs: `gh api repos/jlord42/clip-engine/actions/runs/<id>/logs > l.zip` (artifact downloads are blocked by the proxy).
- Campaign finder: `python scout.py` (workflow `scout.yml`, daily): parses https://contentrewards.com/c/discover/clipping
  via the r.jina.ai reader and sends the top 10 by money-left-per-clipper to Telegram.
- Windows PC: `run.bat` (keys from `.env`, see `.env.example`). Currently unused: the owner has no personal PC.

## Architecture (clipper.py, one pass per run)

1. `handle_telegram`: reads Telegram updates since `tg_offset`. A pasted link → "which campaign?" buttons
   (`c:<lk>:<i>`) → queued in `state["links"]` for 3 days (words `full`/`split` in the message set the template).
   `ok:<key>`/`no:<key>` approve/reject a pending clip; approval replies with the campaign's posting checklist.
   Only messages from `TELEGRAM_CHAT_ID` count.
2. `moments(campaign, links)` yields candidate moments `{id, url, title, who, views, section, game_id, layout}`.
   Sources: pasted links (first), `twitch_vods` (viewer clips of that VOD), `twitch` (top clips by views),
   `youtube` (most-replayed heatmap), `videos` (any yt-dlp link or a local glob like `inbox/*.mp4`: heatmap, else
   `loudness_heatmap`). `peak_windows` turns any per-second heatmap into non-overlapping clip windows.
3. `make_and_send`: download → `analyse` (8 frames: face via `FaceMatcher` against the campaign's `face` photo, or
   Haar if none; `webcam_rect` = still straight edges around the face; `motion` of the area outside the webcam) →
   template choice → `transcribe` (faster-whisper, English, audio decoded by ffmpeg) → `build_ass` → render → Telegram.
   - `split`: rounded glowing webcam card on top (height follows the webcam's shape), captions in the gap, gameplay band below.
   - `full`: 9:16 crop centred on the person, captions at `FULL_CAPTION_Y`.
   - `auto`: split if a webcam is found and motion ≥ `min_motion`, else full.
4. `main`: `NotUsable` (Just Chatting, no matching face, lobby) marks a moment seen forever; other errors get one retry
   (`state["failed"]`). Max `MAX_CLIPS_PER_RUN` clips and 3× that many attempts per run.

`state.json` is committed by the workflow after each run (`git pull --rebase` then push). Pull before editing it.
To redo clips in a new design, clear `seen`, `pending` and `failed` in `state.json` and push.

Per-campaign settings live in `campaigns.json`; the README lists every key. Adding a campaign = the owner pastes its
rules + footage link; set sources, `tags` (required caption text), `layout`, `platforms`, `rules`, and `face` if the
template should frame one person.

## Constraints learned the hard way

- YouTube blocks downloads from GitHub's servers ("Sign in to confirm you're not a bot"). The fix the owner approved is
  running on a home PC (repo variable `RUNNER=self-hosted`); cookie/proxy workarounds were refused. With no PC, only
  Twitch, Google Drive and similar sources work.
- Never run two runners at once: both would consume the same Telegram updates.
- ffmpeg filter paths: the `ass=` filter gets a bare file name with `cwd` set to its folder (`C:\` paths break filters);
  fonts load from `../fonts` (Anton, OFL).
- `opencv-python-headless<5`: 5.x removed the Haar detector. YuNet/SFace models download from
  media.githubusercontent.com into `models/` (cached in Actions). Reference photos are shrunk to 640px: YuNet misses a
  face that fills a large photo.
- `min_motion` 15 comes from real clips: gameplay scored 22–65, lobbies/menus/Discord 2.5–14.
- From a cloud session, Twitch, Telegram and YouTube are unreachable; test by dispatching the workflow. reachclipping.com,
  r.jina.ai, mcp.exa.ai and www.youtube.com are allowed in the "My forks" environment.
- Third-party Actions are pinned to commit SHAs (the job holds the Telegram/Twitch secrets and `contents: write`).
