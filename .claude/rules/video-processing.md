---
paths:
  - "clipper.py"
  - "fonts/**"
  - "faces/**"
---
# Video processing conventions
- Output is 1080×1920, libx264 CRF 24, AAC 128k, `+faststart`; keep under Telegram's 50 MB `sendVideo` limit.
- ffmpeg filters: `ass=<bare name>:fontsdir=../fonts` with `cwd` = the .ass folder (Windows `C:\` breaks filter paths).
- Dimensions passed to crop/scale must be even (`// 2 * 2`).
- Layout constants (`CARD_*`, `caption_y`, `seam`, `FULL_CAPTION_Y`) keep captions clear of TikTok/Reels UI:
  top ~100 px, bottom ~300 px, right ~120 px.
- Any visual or filter change: verify with a preview run before normal runs (it is the owner's live feed).
- Thresholds (`min_motion`, face match 0.363, `pick_face` ≥ 3 frames) come from real clips; change them only with preview evidence.
