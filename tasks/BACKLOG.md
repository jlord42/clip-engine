# Backlog (roadmap)

Ordered. Module names: docs/TECHNICAL_ARCHITECTURE.md.

1. **First paid clip (owner + verify):** owner approves one clip, posts it, submits on Whop; Claude confirms the
   approval in the run log. Nothing else proves the business works.
2. **Published-link capture** (distribution/analytics): reply to a clip in Telegram with the TikTok/IG/YT/X post
   links → stored per clip and platform in state. Foundation for views/earnings tracking. Free.
3. **TJR as campaign two** (preview its files with clip.yml inputs `preview_only` + `link` + `campaign: TJR`) (sources): configured and paused; separation tested in code. Blocked on the owner joining
   and sending the 4 reference files; then download test on GitHub + preview + owner's go-ahead to activate.
4. **Campaign comparison** (discovery): scout drops non-English / repost-only / app-advert campaigns and reports
   rate, money left per clipper, platforms; joined campaigns listed with payment facts and deadlines.
5. **YouTube discovery via RSS** (sources): new uploads of listed channels → Telegram "new video" note with a
   one-tap "clip from files/PC" reminder. Processing still needs campaign files or a home machine.
6. **Views + earnings ledger** (analytics): owner-entered approved views / payouts per campaign (actuals only),
   weekly summary in Telegram. Dashboard only after real data exists.
7. **Publishing automation** (distribution): only after earnings justify it (Postiz $29/month or audited APIs).
8. **Home machine runner** (orchestration): unlocks YouTube downloads; hardware is an owner decision.
9. **Telegram actions:** regenerate, edit caption, flag; publishing queue for approved clips.
10. **Learning loop:** tune `viral.WEIGHTS` from real views; optional LLM scoring (owner approval, paid per call).
11. **Podcast template:** active-speaker framing (diarisation; needs a worker machine).
12. **Two-person / podcast framing** (diarisation on a worker machine, or active-speaker detection).
13. **YouTube RSS discovery + podcast RSS** (audio-only needs an audiogram template).
14. **Optional AI scoring** of top candidates only (owner approval; small per-clip cost) for BUGS #18.
