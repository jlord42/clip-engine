# Decisions

Newest first. Format: date · decision · why.

- 2026-12-10 · Brand is ClippingViralHQ (was ClippingCartelHQ) · owner renamed the YouTube channel; Supabase project keeps its old name.
- 2026-12-09 · Free route only: direct YouTube + Instagram first, TikTok prepared, X only after cost approval; no Postiz · owner.
- 2026-12-09 · Test mode by default (repo variable PUBLISH_MODE unset): YouTube/TikTok private, Instagram/X not posted; clips approved in test mode never go public later · owner: no public posts until an approved controlled live test.
- 2026-12-09 · Instagram via "Instagram Login" dashboard token (no Facebook Page), refreshed weekly into the private Supabase table app_tokens · simplest one-time step for a phone-first owner; a rotating token can't live in the public repo.

- 2026-12-09 · Publishing goes through one interface (`publisher.py`) with direct official APIs first and Postiz as the paid fallback · owner wants all four platforms automated without depending on one provider; TikTok/YouTube direct posts stay private until audited.
- 2026-12-09 · A platform reported "not connected" for a clip is never auto-posted later · the owner may have posted it by hand: avoids duplicates.
- 2026-12-09 · Finished clips are stored privately: Supabase private bucket (free plan) with 1-hour signed URLs only for Instagram; without Supabase, only the bot's Telegram copy. Never GitHub releases/branches · owner: no public clip URLs before approval. R2 rejected for now: needs a billing checkout.
- 2026-12-09 · Approval covers only the platforms shown on the clip (snapshot in `pending.platforms`, intersected with the campaign's current list); a campaign without a platform list publishes nowhere · owner: no silent extra platforms.
- 2026-12-09 · Submission via Whop API only when proven; otherwise a one-tap Telegram prompt, recorded only on Whop's id or the owner's press · never fabricate submissions.
- 2026-12-09 · Supersedes 2026-12-07 "Buffer free plan, not Postiz": owner now wants automated publishing; Postiz trial put to the owner as a decision (Buffer's API cannot upload video yet).

- 2026-12-07 · Every clip must be 1080×1920 with square pixels and ≤ 2% stretch, checked in code before sending · owner requirement.
- 2026-12-07 · Claude never joins campaigns; the owner joins in Whop, then Claude switches the config on · account access.

- 2026-12-07 · ClippingCartelHQ is multi-campaign, multi-creator; Jason is the first campaign only · owner's vision.
- 2026-12-07 · Jason stays gameplay-only; Just Chatting not enabled · owner, while stabilising.
- 2026-12-07 · Fixes go in the shared engine (captions, loudness, webcam shape) not Jason-specific code · reuse.
- 2026-12-07 · Post captions use spoken lines without AI; swearing skipped · no API cost; AI hooks need owner's OK.

- 2026-12-07 · Project infrastructure under `docs/`, `tasks/`, `.claude/` · long single conversation was costly.
- 2026-12-07 · Buffer free plan, not Postiz Cloud ($29/mo) · not earning yet; revisit when > $29/mo.
- 2026-12-07 · Skip AutoClip and the yt-dlp fork · AutoClip needs a PC + paid LLM keys; the fork equals upstream.
- 2026-12-03 · Twitch/Drive campaigns only; TJR removed · no home PC, work PC must not run a downloader.
- 2026-12-03 · Broad niche account names, one set per niche · many campaigns; campaigns reject off-niche accounts.
- 2026-12-02 · Templates `split` / `full` / `auto`, per-link override with the words full/split · vlogs + gaming.
- 2026-12-02 · Trend research on request only (option A) · scheduled research would spend credits every week.
- 2026-12-02 · Agency starter kits (startclipping.com) not worth it · upsells, $1,000 "client" = $200 cut.
- 2026-12-02 · Camera must be the campaign creator (SFace vs photo); speaker-switching not built · reliability.
- 2026-12-02 · Gameplay only for Jason (`gameplay_only`, `min_motion: 15`) · owner's requirement; threshold from real clips.
- 2026-12-02 · Preview runs push to a `previews` branch · Actions artifacts unreachable from cloud sessions.
- 2026-12-01 · No YouTube cookie/proxy workarounds · breaks YouTube's terms; blocked by safety review.
- 2026-12-01 · Telegram as the control panel, human approval before posting · free, phone-first, platform APIs need audits.
- 2026-12-01 · No LLM in the hourly pipeline · viewer signals (clip views, heatmap, loudness) are free.
