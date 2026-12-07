# Data schema

There is no database. State is two JSON files in the repo.

## state.json (written by every run, committed by `clip.yml`)
| Key | Type | Meaning |
|---|---|---|
| `tg_offset` | int | next Telegram update id to read |
| `seen` | [moment id] | clips sent, or skipped for good (`NotUsable`) |
| `failed` | {moment id: count} | failures; skipped once count ≥ 2 |
| `pending` | {key: {source, campaign, caption, checklist}} | sent, waiting for Approve/Reject (key = md5(id)[:12]) |
| `done` | {key: {…pending fields, status}} | `approved` / `rejected` |
| `asks` | {lk: {url, layout}} | pasted links waiting for a campaign button |
| `links` | [{url, layout, campaign, added}] | queued links, dropped after 3 days or on failure (`added: 0`) |

Moment ids: Twitch clip id · `yt:<video>@<sec>` · `url:<id>@<sec>` · `file:<name>@<sec>`.
**Redo clips:** clear `seen`, `pending`, `failed` and push (old Telegram buttons then do nothing).
**Conflicts:** the workflow does `git pull --rebase` before pushing; pull before editing locally.

## campaigns.json (edited by hand / by Claude)
Per campaign: `name` · sources (`twitch`, `twitch_vods`, `youtube`, `videos`) · `hours` · `min_views` ·
`per_video` · `clip_seconds` · `tags` · `layout` (`split`/`full`/`auto`) · `face` · `cam` · `gameplay_only` ·
`min_motion` · `platforms` · `rules`. Meanings: README "Sources" and "Campaign rules".

Destructive edits (clearing `done`, deleting campaigns) need the owner's OK.
