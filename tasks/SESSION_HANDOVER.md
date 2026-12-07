# Session handover

## 2026-12-07: output and quality investigation

**Measured (run logs, preview renders)**
- Funnel (run 47918820921): 974 unique clips listed (910 week + 176 VOD − 112 duplicates); 930 below 100 views
  (893 below 50); 43 already done; 1 Just Chatting. → Supply of popular clips is the limit, not the filters.
- History (83 runs since 2 Dec): 35 clips sent; skips: Just Chatting 45, lobby 8, no webcam 5; old bugs 52.
- Motion: gameplay 21.6-64.7, lobbies 1.8-13.9 → `min_motion: 15` separates them correctly.
- Speed: ~35 s per clip (15 clips in 8.7 min); idle run 27 s. Public repo → Actions minutes free.
- 6 of 7 pending clips re-rendered (run 47919410691): 11-60 s, loudness -11.7…-19.1 LUFS, first caption within 0-1.6 s,
  speech covers 40-93%. Issues: BUGS #2, #3, #9, #10, #11.
- Strongest pending clip: 65d3dea27e52 (1,519 views, opens on its strongest line, clean card); runner-up 307bebd6a15e
  (3,512 views, weak opening, double captions). Not approved/rejected (owner's call).

**Changed:** funnel logging, `clip_ids` preview input, preview keeps mp4/ass/json, ffmpeg fallback. Tests pass.

**Not measured:** views, approvals or earnings of posted clips (nothing posted yet); owner time per clip.

**Exact next action:** BACKLOG #1: in clipper.py `transcribe`, catch the faster-whisper IndexError and retry with
`vad_filter=False`; add `loudnorm=I=-14:TP=-1.5:LRA=11` to both renders; preview with clip_ids
ComfortablePiercingWaffleHumbleLife-p_AXLw__3q4m6s5V and WealthySmokyBeanMrDestructoid-ajZjOv4LU9RGCRKz.
