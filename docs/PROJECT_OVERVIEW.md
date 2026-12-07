# Project overview

**Goal:** a side income from paid clipping campaigns (Content Rewards on Whop, e.g. Reach campaigns). Brands and
streamers pay per 1,000 approved views, or split a fixed pool by share of views.

**What the system does today:** finds the most-watched moments of a campaign's footage, renders 9:16 clips with
captions, and sends them to the owner's Telegram bot for approval. The owner posts by hand (Buffer), then submits each
link on Whop within 30 minutes.

**Who uses it:** one owner. Phone + work PC only (no personal computer), so everything runs on GitHub Actions.
The owner is new to coding: replies end with short, plain next steps and links.

**Live campaigns:** see `campaigns.json` (JasonTheWeen, a $9,000 pool, Twitch). Candidates the owner may join:
Tom Segura, Jo Koy (comedy specials, footage via files after joining). See `tasks/BACKLOG.md`.

**Accounts:** TikTok exists; Instagram, YouTube and X being created under one broad niche name (not decided yet).
Buffer free plan chosen for posting; Postiz Cloud ($29/month, has an API) deferred until clips earn more than that.

Read next: `docs/CONTENT_PIPELINE.md` (how a clip is made), `PROJECT_CONTROL_CENTRE.md` (status).
