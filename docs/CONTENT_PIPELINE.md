# Content pipeline (one hourly run)

1. **Telegram in** (`handle_telegram`): pasted link → campaign buttons → `state.links`; Approve → checklist reply.
1a. **Content category** (`viral.category(campaign.category)`): gaming · podcast · business (incl. trading/finance/
   education) · comedy · entertainment (lifestyle/reactions/challenges) · general. Each has its own score weights,
   clip-length range and default template (`viral.CATEGORIES`).
1b. **Viral engine** (`viral.py`, `ranked_moments`): for videos/files/VODs without a viewer signal, transcribe the
   source (capped by `max_source_minutes`), build sentence-aligned windows (`clip_min_seconds`..`clip_max_seconds`),
   score 0-100 (hook 20, value 15, emotion 15, standalone 15, retention 15, share 10, campaign 10 via `keywords`),
   drop overlaps > 30% and near-repeats (same words), keep `max_clips_per_source` above `min_score`.
   Signals: speech (opening line, strong words, stories, question→answer exchanges), audio (loudness vs the source's
   norm, energy jump vs the previous 10 s, laughter words, a beat before the payoff), visual (ffmpeg `scdet` scene
   changes on the file or a low-res stream copy; gaming/entertainment only). Penalties: weak hook, starts without
   context, needs earlier setup, ends mid-thought, repetitive, dead air. Every score carries evidence per criterion,
   confidence (low/medium/high from signal coverage) and `basis: rule-based` (no AI, no performance data yet).
2. **Candidates** (`moments`): pasted links first, then `twitch_vods`, `twitch`, `youtube`, `videos`. Ordered by
   viewer signal (clip views / heatmap / loudness).
3. **Filters before download:** already `seen`, failed twice, `views < min_views`, Just Chatting when `gameplay_only`.
4. **Download** (`download`): yt-dlp (whole clip, or `--download-sections` for a window) or ffmpeg cut for local files.
5. **Analyse** (`analyse`, 8 frames at 1 fps): face boxes (SFace match to `face` photo, else Haar) → `pick_face`
   (box present in ≥ 3 frames) → `webcam_rect` (still straight edges) → `fit_card`; `motion` outside the webcam;
   `face_x` for full crops. Writes `work/previews/<key>.jpg`.
6. **Template** (`split` webcam card · `full` crop on a big face · `fit` whole frame): `layout` from the link or campaign; `auto` = split if a webcam is found (over gameplay, desktop or charts), else full; `min_motion` (if set) still skips lobbies.
   Split requires a webcam and motion ≥ `min_motion` or the clip is skipped for good.
7. **Captions:** `transcribe` (English, word timestamps) → `build_ass` (3 words per line, active word yellow).
8. **Render:** `render` (blurred backdrop, rounded card with border + glow, gameplay band) or `render_full`
   (9:16 crop at `face_x`). libx264 CRF 24, AAC.
8b. **Shape check** (`check_output`, `check_stretch`): 1080×1920, square pixels, no part stretched or squashed
   more than 2%, or the clip is not sent (counted as an error, retried once).
9. **Send:** `sendVideo` with Approve/Reject, views, source time, link, caption + `checklist`.
10. **Save:** `state.json` after every clip; workflow commits it.

Limits per run: `MAX_CLIPS_PER_RUN` (15 in clip.yml) sent, 3× that attempts.

**Preview run** (`preview_only` input): steps 1-8 only; images, mp4, .ass and metadata JSON pushed to the
`previews` branch; state untouched. `clip_ids` input (space-separated Twitch clip ids) re-renders those clips instead.
**Funnel:** every run prints `Funnel <campaign>: N listed | …` with each drop reason, view buckets and categories.
Use it before changing any visual or filter setting.
