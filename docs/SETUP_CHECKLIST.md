# Owner setup checklist (one time)

Everything the system needs from you, in one place. Where a value is secret it goes into **GitHub secrets**, never
into chat: open https://github.com/jlord42/clip-engine/settings/secrets/actions → **New repository secret** → paste
the name and value exactly as written below. Works from a phone browser. After you add one, tell Claude "added X":
the next hourly run tests it and reports the result in Telegram (run log line `Publishing connections: ...`).

Status legend: ⬜ to do · ✅ done · ⏸ optional.

## A. Essential

### A1. Publishing route: option C chosen 2026-12-09 (Postiz first, direct APIs in parallel). **No payment authorised.** ⬜
Postiz facts checked 2026-12-09 (docs.postiz.com, postiz.com/pricing):
- Standard $29/month (5 channels); 7-day trial on every plan; API included in the trial.
- **The trial needs a payment card and charges it automatically on day 7** unless cancelled before day 7.
  So the trial itself needs your explicit OK; Claude will not start it.
- API supports video posts to TikTok (Direct Post), Instagram (Reels), YouTube (title + visibility) and X, and
  `GET /posts` returns each post's state (QUEUE/PUBLISHED/ERROR), the platform's error and `releaseURL` (live link).
- Risk: GitHub issue #1854 (reported Aug 2026 by a competitor's blog, not confirmed) says TikTok Direct Post on
  Postiz Cloud sometimes fails with "Daily active user quota reached". Postiz does not document whether its Cloud
  TikTok app is audited. Only a real test settles it.

### A2. Connect the four accounts in Postiz (only after you approve the trial) ⏸ ~10 minutes, one time
1. Go to https://postiz.com → **Start free trial**. Sign up with the ClippingCartelHQ email (not your personal one).
2. Instagram must be a **professional** account first: Instagram app → Settings → *Account type and tools* →
   *Switch to professional account* → Creator. (Free; keeps your posts the same.)
3. In Postiz: **Add channel** → TikTok → log in as ClippingCartelHQ → Allow. Repeat for **Instagram (standalone)**,
   **YouTube** and **X**. Each opens the platform's own login page (OAuth); Postiz never sees your password.
4. Postiz → **Settings → Public API** → copy the API key.
5. GitHub secret: name `POSTIZ_API_KEY`, value = that key.

**What Claude does after:** the next run lists the four channels, and the next clip you approve is posted to every
platform its campaign allows; the live links come back to you in Telegram and are stored per clip.
Recurring: none (re-connect only if a platform logs Postiz out).

### A2b. Private storage for finished clips (Supabase, free) — project created by Claude 2026-12-09 ⬜ 2 secrets
Project `clippingcartelhq` (free plan, London, organisation jlord28) with a **private** bucket `clips`
(video/mp4 only, 50 MB max). Storage row security is on with **no policies**, so only the secret key can read or
write; the public URL and anonymous requests are refused. No payment method was added.
1. Open https://supabase.com/dashboard/project/lwkiyrcsqgczvfsmmedu/settings/api-keys
2. **Secret keys** section → copy the secret key (starts `sb_secret_`). If that section is empty, use the
   **Legacy API keys** tab → `service_role` → Reveal → copy.
3. Open https://github.com/jlord42/clip-engine/settings/secrets/actions → **New repository secret**:
   - Name `SUPABASE_URL`, value `https://lwkiyrcsqgczvfsmmedu.supabase.co`
   - Name `SUPABASE_SERVICE_KEY`, value = the key from step 2. Paste it only there, never in chat.

**What Claude does after:** re-runs the `storage-check` workflow on the PR. It uploads a test video, reads it back,
confirms the public URL and keyless requests are refused, confirms a 60-second signed link works, deletes the file
and confirms it is gone. Then clips are stored there from the next hourly run.

### A3. Verify your accounts on Content Rewards (separate from Whop) ⬜ ~5 minutes, one time
Connecting an account to Whop does not verify it for Content Rewards submissions.
1. Open https://contentrewards.com → your profile → **Connected accounts**.
2. Add the TikTok, Instagram, YouTube and X accounts and complete each verification (usually a code in the bio).

**Why:** campaigns reject submissions from unverified accounts.

### A4. Campaign links Claude couldn't open ⬜
1. **TGR:** paste the campaign page link (it looks like `…/c/campaigns/<id>`). Hopvisor has no campaign named TGR.
2. **The Content Rewards campaign you joined** (`whop.com/contentrewards/exp_KZckYGtrnbujDg/app/`): that is the app
   link, not the campaign. Open the campaign and paste its page link.
3. **TJR:** confirm you joined, and paste the 4 reference-file links. TJR stays paused until then.

### A5. Press Approve or Reject on clips in Telegram ⬜
13 JasonTheWeen clips are waiting; none has ever been pressed. Clips made **before** this update are not stored, so
an approved old clip is posted by hand (the bot tells you). Every clip sent from now on publishes itself.

## B. Campaign submission (step 13)

Whop has an official submission endpoint (`POST /bounty_submissions`) but it needs a **user** login token with the
`bounty:submission:create` scope, and it is not yet confirmed that Content Rewards campaigns are Whop "bounties".
Until that is proven, each live post arrives in Telegram as **"📮 Submit now"** with the campaign link and the post
link, plus a ✅ Submitted button (two taps + one paste). Nothing is recorded as submitted unless Whop returns an id
or you press the button. Claude's next step: confirm the route with your first real post. Nothing to do yet.

## C. Optional free / cheap alternatives (only if you skip Postiz, or to drop it later)

| Item | Cost | What you do (one time) | Secrets |
|---|---|---|---|
| **X direct** | X API pay-per-use: ~$0.015 per post (docs.x.com); stats reads cost extra. Needs a card + credit top-up: **your OK first** | developer.x.com, logged in as ClippingCartelHQ → create Project + App → *User authentication settings*: Read and write → *Keys and tokens*: copy API Key + Secret, then **Generate** Access Token + Secret | `X_API_KEY`, `X_API_SECRET`, `X_ACCESS_TOKEN`, `X_ACCESS_SECRET` |
| **YouTube direct** | free | console.cloud.google.com → new project → enable *YouTube Data API v3* → OAuth consent screen: External, then **Publish app** (else the login expires every 7 days) → Credentials → OAuth client (Web), redirect `https://developers.google.com/oauthplayground` → in OAuth Playground (gear icon: use your own credentials) authorise `youtube.upload` + `youtube.readonly` as the ClippingCartelHQ channel → exchange → copy the refresh token. Posts are private until Google's API audit passes (form: support.google.com/youtube/contact/yt_api_form) | `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN` |
| **Instagram direct** | free | Needs the professional account linked to a Facebook Page, and private storage (A2b) for the temporary video link. developers.facebook.com → create Business app → Graph API Explorer: permissions `instagram_basic`, `instagram_content_publish`, `pages_show_list`, `pages_read_engagement`, `instagram_manage_insights` → generate token → exchange for a long-lived token → `/me/accounts` gives a **Page token** (does not expire) and `instagram_business_account` id. Claude can walk you through it live | `IG_USER_ID`, `IG_ACCESS_TOKEN` |
| **TikTok direct** | free | developers.tiktok.com app with Login Kit + Content Posting API, then the audit. Private-only until audited; not recommended while Postiz works | `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, `TIKTOK_REFRESH_TOKEN` |
| **Buffer free plan** | free (3 channels) | Buffer's API is on every plan since May 2026, but video upload and TikTok posting through it were still "in progress" on its roadmap (checked 2026-12-09). Claude will test it if you prefer free over Postiz | — |
| **Context7** (better docs for Claude) | free | context7.com → sign in → create API key → Claude environment settings (network secret for `mcp.context7.com`) | — |

A direct connection, once added, is used instead of Postiz for that platform automatically (free first).

## D. Not needed now
- **Telegram:** already working (bot + chat id secrets set).
- **Supabase / Vercel:** not required. State is kept in `state.json`, committed by every run, so nothing is lost
  between runs. A dashboard (Vercel) and a database (Supabase free tier) are worth it once there are real views and
  earnings to show; Claude will ask first.
- **Local worker / home PC:** only needed for YouTube-only sources (YouTube blocks GitHub's servers). Campaign
  files, Twitch and Drive links work on GitHub today.

## E. Paid items needing your approval
| Item | Price | Status |
|---|---|---|
| Postiz Standard | $29/month (7-day trial) | asked (A1) |
| X API credits (only if X direct instead of Postiz) | ~$0.015/post | not asked |
