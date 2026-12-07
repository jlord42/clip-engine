# Security

## Secrets (GitHub → Settings → Secrets and variables → Actions)
| Secret | Used by |
|---|---|
| `TELEGRAM_BOT_TOKEN` | clipper.py, scout.py (bot @ClippingEngineerBot) |
| `TELEGRAM_CHAT_ID` | only this chat's messages and button presses are obeyed |
| `TWITCH_CLIENT_ID`, `TWITCH_CLIENT_SECRET` | Twitch Helix API (app access token) |

Local runs read the same names from `.env` (gitignored; template `.env.example`). Never paste keys into chat:
the owner saves them in GitHub. The bot token was shown in a screenshot once and was revoked then (2026-12-01).

## Protections in place
- Telegram: updates from any other chat are ignored (`handle_telegram`).
- Error text has the bot token replaced with `***`; the Twitch secret goes in a POST body, not the URL.
- Third-party Actions are pinned to commit SHAs; the clip job has `contents: write` (to save `state.json`) and the secrets.
- `.claude/hooks/guard.py` blocks writing token-like strings or `.env` files, and `git add` of `.env`.

## Repo is public
Anyone can read the code, `campaigns.json`, `state.json` (clip URLs, captions) and run logs. No secrets are in them.
Making it private would cap free Actions at 2,000 minutes/month (hourly runs use more): decide before changing.
