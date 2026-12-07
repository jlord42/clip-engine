# Business model

**Role:** clipper (not agency). The owner joins campaigns, posts clips on their own accounts, and is paid by the
campaign through Whop's Content Rewards. Running an agency (finding brands, recruiting clippers) was considered and
rejected: different work, needs sales; see `tasks/DECISIONS.md`.

**Campaign types**
- **CPM:** fixed $ per 1,000 approved views per platform, often with min/max payout per clip (e.g. Tom Segura: $1/1K,
  $2-$200 per TikTok clip).
- **Pool:** fixed budget split by each clipper's share of approved views once the pool closes
  (JasonTheWeen: $9,000, only counts if your approved views total ≥ 700,000).

**What wins:** volume, speed (post early), and approval (follow each brief exactly). Account niche must match the
campaign; audience must be ≥ 50% US/UK/CA/AU/NZ for the current campaigns.

**Choosing campaigns:** `scout.py` ranks open clipping campaigns by money left ÷ clippers already in it. Fit matters
too: the templates suit streamers (split) and people talking or performing (full). Footage must be reachable from
GitHub (Twitch, Google Drive, Dropbox); YouTube-only sources do not work without a home PC.

**Costs:** GitHub Actions (free, public repo), Telegram (free), Buffer (free, 3 channels). Claude usage for development.
No paid tools yet.

**Unknown:** real view rates for the owner's new accounts; approval rates; actual earnings (none yet).
