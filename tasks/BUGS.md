# Bugs

Format: `#n [severity] title`: evidence → suggested fix. Remove when fixed (note it in CHANGELOG.md).

- **#2 [medium] Webcam outline sometimes too wide** (e.g. 500×224 boxes in real runs); a strip of stream beside the
  webcam can show. → Check with a preview run; tighten `webcam_rect` or set a fixed `cam` for the campaign.
- **#3 [low] One clip failed in transcription:** "boolean index did not match indexed array" (faster-whisper, 2026-12-02).
  Retried once, then skipped. → Reproduce with that clip if it recurs.
- **#4 [low] Full template crop is static:** a person who walks across the frame can drift out. → Per-second face
  track + smoothed crop, only if a vlog campaign needs it.
- **#5 [unverified] Large Google Drive files** may hit Google's virus-scan page and fail to download via yt-dlp.
- **#7 [medium, owner decision] Owner's personal email is public** as the author of commit 17eb38c ("Add files via
  upload", made on github.com). → Owner: turn on GitHub "Keep my email addresses private" for future commits.
  Removing it from history needs a force-push rewrite: only with the owner's OK.
- **#8 [low] VOD clip count varies between runs** (146-232 for the same VOD): Twitch's sorted pagination is not
  stable. Clips missed in one run are usually found in a later one. Watch; no fix planned.
- **#6 [unverified] PC runner path** (`RUNNER=self-hosted`, `run.bat`) never run on Windows.
