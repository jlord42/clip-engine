# Security

## Secrets (GitHub → Settings → Secrets and variables → Actions)
| Secret | Used by |
|---|---|
| `TELEGRAM_BOT_TOKEN` | clipper.py, scout.py (bot @ClippingEngineerBot) |
| `TELEGRAM_CHAT_ID` | only this chat's messages and button presses are obeyed |
| `TWITCH_CLIENT_ID`, `TWITCH_CLIENT_SECRET` | Twitch Helix API (app access token) |
| `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` | private clip store (publisher.Store). The service key bypasses Supabase row security: GitHub secret only, never in code, logs or Telegram |
| `POSTIZ_API_KEY`, `YOUTUBE_*`, `IG_*`, `X_*`, `TIKTOK_*`, `WHOP_USER_TOKEN` | publishing / submission backends (all optional; unset = not connected) |

Local runs read the same names from `.env` (gitignored; template `.env.example`). Never paste keys into chat:
the owner saves them in GitHub. The bot token was shown in a screenshot once and was revoked then (2026-12-01).

## Protections in place
- Telegram: updates from any other chat are ignored (`handle_telegram`).
- Error text has the bot token replaced with `***`; the Twitch secret goes in a POST body, not the URL.
- Third-party Actions are pinned to commit SHAs; the clip job has `contents: write` (to save `state.json`) and the secrets.
- `.claude/hooks/guard.py` (PreToolUse) blocks reading/writing secret files (`.env`, `.env.*` except
  `.env.example`, `*.pem`, `*.key`, SSH keys, `*credentials*.json`, `secrets.json`), shell commands that name them
  (`cat`, `cp`, `git add -f`, `tar`…), and writing token-like strings. `permissions.deny` in `.claude/settings.json`
  repeats the key file rules. Limit: it stops accidents, not deliberate shell obfuscation (e.g. brace expansion);
  normal permission prompts still apply. The same patterns are in `.gitignore`.
- History scan (2026-12-07, all 57 commits, main + previews): no tokens, keys or chat ID. One upload commit made on
  github.com shows the owner's personal email as author (see tasks/BUGS.md #7).

## Repo is public
Anyone can read the code, `campaigns.json`, `state.json` (clip URLs, captions) and run logs. No secrets are in them.
**Finished clips are never stored in the repo** (2026-12-09): they live in a private Supabase bucket (checked private
before each upload; a public bucket is refused) or only in the bot's private Telegram chat. `state.json` holds a
storage reference (`supabase:clips/<key>.mp4`), never a URL. Instagram gets a signed URL that expires in 1 hour,
created at publish time and not stored. Files are deleted after publishing/rejection and after 7 days at most.
The public `previews` branch carries stills and settings only (the workflow deletes preview .mp4s before pushing).
Making it private would cap free Actions at 2,000 minutes/month (hourly runs use more): decide before changing.
