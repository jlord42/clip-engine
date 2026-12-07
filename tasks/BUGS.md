# Bugs

Format: `#n [severity] title`: evidence → suggested fix. Remove when fixed (note it in CHANGELOG.md).

- **#2 [medium] Webcam card can include stream HUD below the webcam.** Confirmed 2026-12-07 on clip
  WealthySmokyBeanMrDestructoid (Fortnite HUD counters inside the card; box 424×328). 1 of 6 inspected clips.
  → Tighten `webcam_rect` bottom/side search, or a fixed `cam` per campaign layout.
- **#3 [medium] Transcription crash** "boolean index did not match indexed array" (faster-whisper). Reproducible:
  clip ComfortablePiercingWaffleHumbleLife-p_AXLw__3q4m6s5V (failed 2026-12-02 and in preview 2026-12-07).
  1 of 7 pending clips lost. → Catch it and retry with `vad_filter=False`, else send without captions.
- **#9 [medium] Post caption is often the stream title** (e.g. "🏆BIGGEST VAL CREATOR TOURNAMENT🏆…", "🔴HELLO🔴…"):
  Twitch clips inherit it. Weak hook text. → When the title looks like a stream title, use the transcript's opening line.
- **#10 [low] Loudness varies -11.7 to -19.1 LUFS** across 6 clips; quiet clips play weak. → ffmpeg `loudnorm` to -14 LUFS.
- **#11 [low] Double captions** when the stream has its own burned-in subtitles (2 of 6 clips). → Watch; owner can reject.
- **#4 [low] Full template crop is static:** a person who walks across the frame can drift out. → Per-second face
  track + smoothed crop, only if a vlog campaign needs it.
- **#5 [unverified] Large Google Drive files** may hit Google's virus-scan page and fail to download via yt-dlp.
- **#7 [medium, owner decision] Owner's personal email is public** as the author of commit 17eb38c ("Add files via
  upload", made on github.com). → Owner: turn on GitHub "Keep my email addresses private" for future commits.
  Removing it from history needs a force-push rewrite: only with the owner's OK.
- **#8 [low] VOD clip count varies between runs** (146-232 for the same VOD): Twitch's sorted pagination is not
  stable. Clips missed in one run are usually found in a later one. Watch; no fix planned.
- **#6 [unverified] PC runner path** (`RUNNER=self-hosted`, `run.bat`) never run on Windows.
