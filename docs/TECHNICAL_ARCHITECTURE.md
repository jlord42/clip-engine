# Technical architecture

**Stack:** Python 3.12 · ffmpeg (static build) · yt-dlp · faster-whisper (CPU, `base`) · OpenCV 4.x (Haar, YuNet,
SFace) · numpy · requests. No web app, no database server, no frontend. Runs on GitHub Actions (ubuntu-latest);
`RUNNER=self-hosted` repo variable would move it to a PC runner (not set up: no personal PC).

**Files:** `clipper.py` (whole pipeline) · `scout.py` (campaign finder) · `campaigns.json` (config) · `state.json`
(progress, committed by the workflow) · `test_clipper.py` (assert script) · `.github/workflows/{clip,scout}.yml`
· `fonts/` (Anton, OFL) · `faces/` (reference photos) · `models/` (YuNet/SFace, gitignored, cached in Actions).

## Business modules → where they live

| # | Module | Code | Status |
|---|---|---|---|
| 1 | Content discovery | `scout.py` (Content Rewards list → Telegram daily) | ✅ ranks by money/clipper; ignores fit |
| 2 | Creator & source management | `campaigns.json`; `moments`, `top_clips`, `vod_clips`, `youtube_moments`, `video_moments`, `link_moments` | ✅ Twitch, VOD, links, files · ⚠️ YouTube blocked on GitHub |
| 3 | Viral intelligence | viewer signals: clip views, YouTube heatmap, `loudness_heatmap` | ⚠️ no trend/LLM layer (by choice: research on request) |
| 4 | Clip detection & timestamps | `peak_windows`, `vod_clips`, `top_clips` | ✅ · 🐞 `top_clips` fetches only 20 (BUGS #1) |
| 5 | Video processing | `download`, `analyse` (`FaceMatcher`, `pick_face`, `webcam_rect`, `fit_card`, `motion`), `render`, `render_full`, `card_assets` | ✅ split + full templates |
| 6 | Captions & hooks | `transcribe`, `build_ass` (Anton, 3 words, yellow active word, pop) | ✅ captions · ❌ hook text (title = source title) |
| 7 | Quality assurance | `NotUsable` filters (Just Chatting, no matching face, lobby by `min_motion`), owner's Approve button, preview runs | ✅ |
| 8 | Publishing & scheduling | Telegram approval + `checklist`; owner posts via Buffer | ⚠️ manual by design (Postiz deferred) |
| 9 | Performance analytics | — | ❌ not built |
| 10 | Monetisation tracking | — | ❌ not built (Whop dashboard is the source of truth) |
| 11 | Orchestration | `main`, `handle_telegram`, `clip.yml` (hourly), `scout.yml` (daily), `state.json` | ✅ |

Data flow: `scout` → owner joins → `campaigns.json` → (hourly) `handle_telegram` → `moments` → filters →
`make_and_send` → Telegram → owner approves → checklist → owner posts → Whop. Details: `docs/CONTENT_PIPELINE.md`.

## Constraints learned the hard way
- YouTube blocks downloads from GitHub's servers ("Sign in to confirm you're not a bot").
- Never run two runners at once: both consume the same Telegram updates.
- `ass=` filter gets a bare file name with `cwd` set to its folder (`C:\` paths break filters); fonts from `../fonts`.
- `opencv-python-headless<5` (5.x removed Haar). Models download from media.githubusercontent.com. Reference photos
  are shrunk to 640px (YuNet misses a face that fills a big photo).
- faster-whisper's PyAV decoder broke across versions: audio is decoded by ffmpeg and passed as a numpy array.
- apt mirrors hung for 10+ min: ffmpeg comes from `FedericoCarboni/setup-ffmpeg` (pinned SHA).
- Actions artifacts are unreachable from cloud sessions: previews go to the `previews` branch instead.
- From a cloud session Twitch, Telegram and YouTube video hosts are blocked: test by dispatching the workflow.
