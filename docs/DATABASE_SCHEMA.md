# Data schema

There is no database. State is two JSON files in the repo.

## state.json (written by every run, committed by `clip.yml`)
| Key | Type | Meaning |
|---|---|---|
| `tg_offset` | int | next Telegram update id to read |
| `seen` | [moment id] | clips sent, or skipped for good (`NotUsable`) |
| `failed` | {moment id: count} | failures; skipped once count ≥ 2 |
| `pending` | {key: {source, campaign, caption, checklist, layout, platforms, msg_id, tg_file_id, file_ref, moment}} | sent, waiting for Approve/Reject (key = md5(id)[:12]). `platforms` = what the clip showed (approval covers only these); `file_ref` = private store reference `supabase:<bucket>/<key>.mp4` (not a URL); `moment` = what Redo re-renders |
| `publish` | {key: {campaign, caption, platforms, file_ref, tg_file_id, msg_id, approved_at, finished, posts: {platform: {status, backend, id, url, privacy, warning, tries, error, at, submission: {status, via, ref, at}}}}} | approved clips. Post status `queued`/`processing`/`posted`/`gave_up`/`not_connected`/`manual`; submission `asked`/`submitted` |
| `redo` | [{campaign, moment}] | Redo presses; re-rendered first on the next run with the next template |
| `edits` | {prompt message id: key} | open "reply with the new caption" prompts |
| `stats_at` | unix time | last views refresh (every 6 h) |
| `done` | {key: {…pending fields, status}} | `approved` / `rejected` / `redo` |
| `asks` | {lk: {url, layout}} | pasted links waiting for a campaign button |
| `links` | [{url, layout, campaign, added}] | queued links, dropped after 3 days or on failure (`added: 0`) |

| `clips` | {key: {campaign, creator, category, source_platform, source_url, section, score, score_basis, confidence, hook, template, sent, status, posts, views, earnings_usd}} | performance ledger: one record per sent clip; `status` follows approval; `posts`/`views`/`earnings_usd` are filled once publishing is recorded (not yet built) |

Moment ids: Twitch clip id · `yt:<video>@<sec>` · `url:<id>@<sec>` · `file:<name>@<sec>`.
**Redo clips:** clear `seen`, `pending`, `failed` and push (old Telegram buttons then do nothing).
**Conflicts:** the workflow does `git pull --rebase` before pushing; pull before editing locally.

## campaigns.json (one entry per campaign; adding a campaign = adding an entry)
- **Engine settings:** `name` · `active` (false = paused) · `max_per_run` · sources (`twitch`, `twitch_vods`,
  `youtube`, `videos`) · `hours` · `min_views` · `per_video` · `clip_seconds` · `layout` (`split`/`full`/`auto`) ·
  `face` · `cam` · `gameplay_only` · `min_motion` · `language` · `tags` · `fallback_caption` · `mask_swears` ·
  `platforms` · `rules` · engine: `min_score` · `clip_min_seconds` · `clip_max_seconds` · `max_clips_per_source` ·
  `max_source_minutes` · `keywords` · `vod_analysis` (`engine` = analyse Twitch VODs instead of viewer clips).
- **Campaign facts** (for comparing campaigns; the engine ignores them): `id` · `url` · `creator` · `category` ·
  `joined` · `payment` (e.g. `{"type": "pool", "pool_usd": 9000, "min_total_views": 700000}` or
  `{"type": "cpm", "usd_per_1k": 1.0, "max_per_clip_usd": 200}`) · `deadline` · `budget_usd` · `notes`.
- `check_campaigns()` warns in every run log about unknown keys (typos), missing sources, bad layouts.
Meanings of engine settings: README "Sources" and "Campaign rules".

Destructive edits (clearing `done`, deleting campaigns) need the owner's OK.

### Supabase (project clippingcartelhq, private; named before the brand became ClippingViralHQ)
- Storage bucket `clips` (private, mp4, 50 MB): finished clips until published/rejected/7 days.
- Table `public.app_tokens` (name, value, updated_at): rotating OAuth tokens (Instagram). Row security on, no
  policies, no anon/authenticated privileges.
- Post status `held_test`: not posted because the clip was approved in test mode (final).

### Publishing / submission campaign keys (2026-12-09)
- `visibility`: `public` (default) / `unlisted` / `private` for YouTube uploads.
- `whop_bounty_id`: Whop bounty id (`bnty_…`) for API submission; without it the owner gets a "Submit now" message.
- `submit: false`: never ask to submit (test campaigns).
- `clips[key].posts` mirrors `publish[key].posts` (url, id, status, backend); `clips[key].views[platform]` =
  {views, likes, comments, shares, at}; `clips[key].earnings_est_usd` = CPM estimate (pool campaigns: null).
