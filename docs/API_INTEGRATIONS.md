# API integrations

| Service | Used for | Auth | Notes |
|---|---|---|---|
| Telegram Bot API | send clips (`sendVideo`, 50 MB max), buttons (`answerCallbackQuery`), read updates (`getUpdates`; each run logs counts) | `TELEGRAM_BOT_TOKEN` | Only one runner may poll. Updates kept by Telegram for 24 h. |
| Twitch Helix | `/users`, `/clips` (sorted by views, paginated), `/videos` | app token from `TWITCH_CLIENT_ID/SECRET` | `/clips` returns `video_id`, `vod_offset`, `game_id` (Just Chatting = 509658) |
| yt-dlp | download clips/sections, video metadata incl. YouTube `heatmap` | none | Works from GitHub for Twitch; YouTube blocked on GitHub |
| Content Rewards | public campaign list `/c/discover/clipping` | none | Read via `https://r.jina.ai/` (JS-rendered page). Campaign rules/files visible only after joining. |
| OpenCV Zoo | YuNet face detector, SFace recogniser (ONNX) | none | media.githubusercontent.com |
| Hugging Face | faster-whisper `base` model | none | cached in Actions |

**Not integrated (decided):** Postiz Cloud (API for auto-posting, $29/month: deferred) · Buffer (no public API for
new developers: used by hand) · AutoClip (needs a PC + paid LLM keys) · YouTube cookies/proxies (refused).

**Agent Reach** (`jlord42/agent-reach`, installed per session with `pip install`): read-only web/YouTube/Reddit
search for research on request. Needs hosts allowed in the "My forks" environment (www.youtube.com, mcp.exa.ai,
r.jina.ai are).
