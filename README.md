# Clip engine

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

## Settings
- Fewer or more clips per run: add `MAX_CLIPS_PER_RUN: "3"` under `env:` in the workflow (default 5).
- How often it runs: the `cron` line in `.github/workflows/clip.yml`.
- Button presses are picked up on the next run, so an approval can take up to 2 hours to get its reply.

## Test locally
`python test_clipper.py` (needs ffmpeg).
