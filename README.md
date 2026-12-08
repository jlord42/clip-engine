# Clip engine

**Project status, priorities and how to work on this with Claude: [PROJECT_CONTROL_CENTRE.md](PROJECT_CONTROL_CENTRE.md).**

Every 2 hours this finds the most re-watched moments of your campaign streamers
(YouTube's "most replayed" graph, or Twitch's most-viewed clips),
turns each into a 9:16 video with big captions, and sends it to your Telegram with
✅ Approve / ❌ Reject buttons. Approve, and the bot replies with the caption to copy.
Save the video from Telegram and post it to TikTok / Shorts / Reels, then submit the link on Whop.

## One-time setup (about 15 minutes, all doable on a phone)

1. **Telegram bot**: in Telegram, message `@BotFather`, send `/newbot`, follow the steps.
   Keep the token it gives you. Then open your new bot and send it any message.
2. **Your chat ID**: send your new bot the message `hi`. Then open this in a browser, with your
   token pasted straight after `bot` (no space, no `<` `>`):
   `https://api.telegram.org/botYOUR_TOKEN/getUpdates`
   Find `"chat":{"id":` and copy the number after it. If you only see `"result":[]`,
   send the bot another message and reload the page.
3. **Twitch app**: go to https://dev.twitch.tv/console/apps, then **Register Your Application**:
   any name, redirect URL `http://localhost`, category *Other*, client type *Confidential*.
   Copy the **Client ID**, then press **New Secret** and copy it.
4. **GitHub secrets**: in this repo, go to **Settings → Secrets and variables → Actions → New repository secret**
   and add four secrets:
   `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `TWITCH_CLIENT_ID`, `TWITCH_CLIENT_SECRET`.
5. **Campaigns**: edit `campaigns.json`, adding one entry per campaign you joined:
   - `youtube`: channel links, like `https://www.youtube.com/@TJRTrades`
   - `twitch`: Twitch usernames
   - `per_video` / `clip_seconds`: how many moments to cut from each YouTube video, and how long
   - `tags`: hashtags or mentions the campaign requires
   - `hours`: how far back to look
   - `min_views`: skip clips with fewer views
6. **First run**: go to **Actions → clip → Run workflow**. Clips arrive in Telegram within about 10 minutes.

## Sources a campaign can use (campaigns.json)
- `twitch`: usernames. Their most-viewed clips, checked every hour (this also covers live streams: viewers clip them as they happen).
- `twitch_vods`: past-stream IDs (from `twitch.tv/videos/<ID>`). Cut from the clips viewers made of that stream.
- `youtube`: channel links. Their newest videos' "most replayed" moments (PC runs only: YouTube blocks GitHub).
- `videos`: any video link yt-dlp can read (a YouTube video, a Kick VOD...), or a file pattern like `inbox/*.mp4`
  for files you drop into the `inbox` folder on your PC. Uses "most replayed" when YouTube has it, else the loudest moments.

## Campaign rules (campaigns.json)
- `active: false` pauses a campaign; `max_per_run` caps its clips per run so other campaigns get a turn.
- `language` (caption language, default `en`); `fallback_caption` when no clean spoken line exists for the post caption.
- Campaign facts for comparing campaigns (`id`, `url`, `creator`, `payment`, `deadline`, …): docs/DATABASE_SCHEMA.md.
- Each run log starts with `Config warning:` lines if a setting is misspelled or a campaign has no sources.
- `layout`: `split` (webcam card over gameplay), `full` (full-screen vertical, for vlogs/IRL/talking),
  or `auto` (split when a webcam is found over gameplay, desktop or charts, else full). Paste a link with the word
  `full` or `split` in the message to override it for that video.
- `tags`: added to every caption. `face`: photo in `faces/` so only that streamer's webcam is framed.
- `gameplay_only` (skip Twitch Just Chatting), `min_motion` (skip lobbies/menus; real gameplay scores 20-65).
- `platforms` and `rules`: sent with every clip and again when you approve it, as your posting checklist.

## Campaign finder
Every morning (`scout.yml`) Telegram gets the 10 best open clipping campaigns on Content Rewards,
ranked by money left in the budget per clipper already in it. Pick one and ask Claude to set it up.

## Settings
- Fewer or more clips per run: add `MAX_CLIPS_PER_RUN: "3"` under `env:` in the workflow (default 5).
- How often it runs: the `cron` line in `.github/workflows/clip.yml`.
- Button presses are picked up on the next run, so an approval can take up to 2 hours to get its reply.

## Test locally
`python test_clipper.py` (needs ffmpeg).
