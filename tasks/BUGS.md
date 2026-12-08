# Bugs

Format: `#n [severity] title`: evidence → suggested fix. Remove when fixed (note it in CHANGELOG.md).

- **#4 [low] Full template crop is static:** a person who walks across the frame can drift out. → Per-second face
  track + smoothed crop, only if a vlog campaign needs it.
- **#5 [unverified] Large Google Drive files** may hit Google's virus-scan page and fail to download via yt-dlp.
- **#7 [medium, owner decision] Owner's personal email is public** as the author of commit 17eb38c ("Add files via
  upload", made on github.com). → Owner: turn on GitHub "Keep my email addresses private" for future commits.
  Removing it from history needs a force-push rewrite: only with the owner's OK.
- **#8 [low] VOD clip count varies between runs** (146-232 for the same VOD): Twitch's sorted pagination is not
  stable. Clips missed in one run are usually found in a later one. Watch; no fix planned.
- **#6 [unverified] PC runner path** (`RUNNER=self-hosted`, `run.bat`) never run on Windows.
- **#12 [low] Webcam card can still cut a faint webcam edge** (e.g. WealthySmokyBean: left/top edges too faint to
  detect, card trims part of the webcam). Partial fix of #2. → More real frames; maybe colour/temporal cues.
- **#13 [low] Post captions without AI are basic**: 3 of 4 test clips fell back to "<creator> moment 😂" because their
  speech was all swearing or fragments. Owner can edit before posting. → Optional AI hook later (costs; owner's OK).
- **#11 [low] Double captions** when the stream has its own burned-in subtitles (2 of 6 clips, 2026-12-07). → Watch;
  owner can reject.
- **#14 [medium, mitigated] Caption count varies between runs for the same clip** (65d3dea27e52: 0 / 23 / 74 / 102 /
  107 / 137 words across runs; another clip steady at 38). Cause unknown (download or model variance). Mitigated:
  no-VAD retry, and audible clips with 0 words are retried instead of sent. → Log shows `Transcript:` per clip; watch.
- **#15 [medium, improved] Engine scores cluster:** was 75-77; with penalties + categories 67-80 on the same footage,
  synthetic story 80 vs filler 13. Top picks from one source still sit close together. → Tune `viral.WEIGHTS` with real performance data; optional LLM scoring (owner approval).
- **#16 [low] `fit` template shows a small picture** for wide screen shares (readable on phone? unverified).
  → Accept for now; zoom to the active region later.
- **#17 [unverified] Kick sources** untested on GitHub.
- **#18 [medium] Rule-based hooks can't judge meaning:** "You know what I mean?" scores as a question hook (real VOD
  test 2026-12-08, 2 of 5 moments). → Optional AI scoring (owner approval), or performance-tuned weights.
