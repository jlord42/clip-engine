# Project overview

**ClippingCartelHQ** is a multi-campaign, multi-creator clipping business: as many suitable Content Rewards (and
similar) campaigns as possible, sourcing Twitch streamers, YouTubers, podcasts, gaming, comedy and entertainment
creators. JasonTheWeen is only the first campaign; nothing in the engine is specific to him or to Twitch.

**Goal:** a side income from paid clipping campaigns (Content Rewards on Whop, e.g. Reach campaigns). Brands and
streamers pay per 1,000 approved views, or split a fixed pool by share of views.

**What the system does today:** finds the most-watched moments of a campaign's footage, renders 9:16 clips with
captions, and sends them to the owner's Telegram bot for approval. The owner posts by hand (Buffer), then submits each
link on Whop within 30 minutes.

**Who uses it:** one owner. Phone + work PC only (no personal computer), so everything runs on GitHub Actions.
The owner is new to coding: replies end with short, plain next steps and links.

**Live campaigns:** see `campaigns.json` (JasonTheWeen, a $9,000 pool, Twitch). Candidates the owner may join:
Tom Segura, Jo Koy (comedy specials, footage via files after joining). See `tasks/BACKLOG.md`.

**Accounts (owner-reported 2026-12-07):** ClippingCartelHQ accounts on TikTok, Instagram, YouTube and X are created
and **connected to Whop**; a separate business email exists. Not yet set up or tested: Buffer, any automated
publishing, and a Content Rewards submission + approval end to end. Status table: `docs/API_INTEGRATIONS.md`.

Read next: `docs/CONTENT_PIPELINE.md` (how a clip is made), `PROJECT_CONTROL_CENTRE.md` (status).
