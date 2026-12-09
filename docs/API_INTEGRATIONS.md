# API integrations

## Connection status (2026-12-07)
| Piece | Status | Who sets it up |
|---|---|---|
| Social accounts (TikTok, Instagram, YouTube, X) | ✅ created, ✅ connected to Whop (owner-reported) | done |
| Content Rewards submission + approved views | ❌ never done: first submission is the next milestone | owner |
| Telegram bot (clips, buttons, links, checklist) | ✅ operational; approval press not yet exercised by the owner | done |
| GitHub Actions (hourly clips, daily scout) | ✅ operational | done |
| Twitch API | ✅ operational | done |
| YouTube discovery | ⚠️ possible (see below), not built | Claude |
| YouTube download from GitHub | ❌ blocked by YouTube's bot check (not bypassed) | needs a home machine or campaign files |
| Video processing | ✅ split + full templates, captions, -14 LUFS | done |
| Buffer | ❌ not connected (API can't upload video yet, 2026-12-09) | — |
| Automated publishing | ✅ built 2026-12-09 (`publisher.py`), ❌ no account connected yet | owner: docs/SETUP_CHECKLIST.md |
| Published-URL / views / earnings tracking | ✅ built (URLs from each platform, stats every 6 h); waits for a connection | — |
| Campaign submission | ⚠️ Whop API route built, unproven; Telegram "Submit now" prompt meanwhile | owner: first real post proves it |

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

## YouTube feasibility
- **Discovery (free):** each channel's RSS feed `https://www.youtube.com/feeds/videos.xml?channel_id=<id>` lists the
  latest ~15 uploads, no key. YouTube Data API v3: free 10,000 units/day with a Google Cloud API key (a channel's
  uploads via `playlistItems` ≈ 1 unit per 50 videos; `search` = 100 units; `videos.list` gives views and
  live status). Neither gives "most replayed"; that comes from the watch page via yt-dlp.
  UNVERIFIED: whether the RSS feed is reachable from GitHub's servers.
- **Download / processing:** blocked from GitHub (all 14 TJR videos, 2026-12-01: "Sign in to confirm you're not a bot").
  We do not bypass it (no cookies/proxies). Legitimate routes: campaign-provided files (Drive/Dropbox, works now via
  `videos`), or a runner on a home machine (needs hardware: owner decision). The official API cannot download other
  channels' videos.
- **Livestreams:** `videos.list` / RSS show live and upcoming streams; clipping them has the same download limit.
- **Duplicates:** moment ids are per source (`yt:<video>@<sec>`, Twitch clip ids). The same moment uploaded to both
  Twitch and YouTube is not detected (would need audio fingerprints; backlog).

## Publishing options (manual approval stays in Telegram)
| Route | What it takes | Cost | Notes |
|---|---|---|---|
| Manual from phone | save video from Telegram, post, paste link to Whop | free | works today |
| Buffer | free plan, 3 channels | free | no public API for new developers (UNVERIFIED for 2026) → can't be driven by the bot |
| Postiz Cloud | API + pre-approved platform apps | $29/month (seen 2026-12-07) | deferred until earnings > $29/month |
| Direct APIs | TikTok Content Posting API, Instagram Graph API (Business/Creator + Facebook Page + Meta app), YouTube Data API `videos.insert`, X API | free tiers vary | TikTok and YouTube keep posts **private until each app passes an audit** (weeks); X/Instagram limits UNVERIFIED |

## Source discovery assessment (2026-12-08)
| Source | Discovery | Download on GitHub | Status |
|---|---|---|---|
| Twitch clips / VODs | Helix API ✅ | ✅ (HLS sections in Python) | working, real-tested |
| Campaign files (Drive/Dropbox/direct) | given by campaign | expected ✅ (UNVERIFIED until TJR files) | ready to test |
| Local files (`inbox/`) | folder | PC runner only | built, untested on a PC |
| YouTube | RSS + Data API (free) possible, not built | ❌ bot check (not bypassed) | needs campaign files or a home runner |
| Podcasts (RSS) | RSS enclosures list direct audio files | likely ✅ (plain HTTPS audio) | not built; audio-only needs an "audiogram" template |
| Kick | not built | UNVERIFIED | test with a real VOD link |
