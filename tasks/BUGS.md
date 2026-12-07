# Bugs

Format: `#n [severity] title`: evidence → suggested fix. Remove when fixed (note it in CHANGELOG.md).

- **#1 [high] New Twitch clips are never picked up.** `top_clips` asks Twitch for `first: 20` over `hours: 168`;
  all 20 are already `seen`, so the last 6 hourly runs (2026-12-07) each sent 0 clips. → Paginate like `vod_clips`
  (`first: 100` + cursor), or look back `hours: 24`.
- **#2 [medium] Webcam outline sometimes too wide** (e.g. 500×224 boxes in real runs); a strip of stream beside the
  webcam can show. → Check with a preview run; tighten `webcam_rect` or set a fixed `cam` for the campaign.
- **#3 [low] One clip failed in transcription:** "boolean index did not match indexed array" (faster-whisper, 2026-12-02).
  Retried once, then skipped. → Reproduce with that clip if it recurs.
- **#4 [low] Full template crop is static:** a person who walks across the frame can drift out. → Per-second face
  track + smoothed crop, only if a vlog campaign needs it.
- **#5 [unverified] Large Google Drive files** may hit Google's virus-scan page and fail to download via yt-dlp.
- **#6 [unverified] PC runner path** (`RUNNER=self-hosted`, `run.bat`) never run on Windows.
