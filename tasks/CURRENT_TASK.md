# Current task

**Milestone: first clip published and submitted automatically.** (2026-12-09)

Built: Approve → publish to the campaign's platforms (`publisher.py`) → live links in Telegram → submission prompt or
Whop API (`submit.py`) → views every 6 h. Edit caption + Redo buttons. Offline tests pass (`test_publish.py`).

Private clip store live-tested 2026-12-09 (storage-check run 48424947913: 9/9 pass; Supabase project
`clippingcartelhq`, private bucket `clips`). Old preview .mp4s removed from the public previews branch.

Blocked on the owner (docs/SETUP_CHECKLIST.md): a publishing connection (Postiz trial needs his OK: card +
auto-charge day 7; or free Instagram/YouTube direct); Content Rewards account verification; campaign links for TGR and the joined Content Rewards
campaign; TJR access + files; pressing Approve on a clip.

Claude next: when a key lands, dispatch a run, confirm `Publishing connections:` lists the channels, then watch the
first approved clip end to end (post URL, privacy, submission response). Verify the Postiz `GET /posts` shape and
OAuth 1.0a on X v2 media upload with the first real calls; fix immediately if they differ.
