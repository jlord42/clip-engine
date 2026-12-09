# Owner setup: connect the accounts (free route, one time)

Updated 2026-12-09. Route chosen by the owner: **free official APIs, no Postiz, no subscriptions.**
Nothing here creates a new social account: it connects the existing ClippingCartelHQ accounts.

**Where secrets go:** https://github.com/jlord42/clip-engine/settings/secrets/actions → *Secrets* tab →
**New repository secret**. Paste keys only there, never in chat. After each part, tell Claude "added <part>":
Claude runs the `connections-check` workflow, which signs in to each account and prints its name **without
posting anything**.

**Safety switch:** publishing runs in **test mode** until you approve a live test. In test mode YouTube and TikTok
uploads are private, and Instagram and X are not posted at all (they have no private posts). Each clip in
Telegram says "TEST MODE". Going live = you tell Claude "approve the live test" and set the repo variable
`PUBLISH_MODE` to `live` (Settings → Secrets and variables → Actions → *Variables* tab).

| # | Part | Cost | Status |
|---|---|---|---|
| 1 | Private storage (Supabase) | free | ✅ done, live-tested 9/9 |
| 2 | YouTube | free | ⬜ ~15 min, computer browser easiest |
| 3 | Instagram | free | ⬜ ~10 min |
| 4 | Content Rewards account verification | free | ⬜ ~5 min |
| 5 | Campaign links (TGR, Content Rewards campaign, TJR files) | free | ⬜ paste in chat |
| 6 | TikTok | free | prepared; later (needs an app review) |
| 7 | X | paid per use | prepared; needs your approval first |

## 2. YouTube (Google OAuth + YouTube Data API)
1. Go to https://console.cloud.google.com and sign in with the Google account that owns the ClippingCartelHQ channel.
   Top bar → project picker → **New project** → name `clippingcartelhq` → Create (no billing needed).
2. Menu → **APIs & Services → Library** → search **YouTube Data API v3** → **Enable**.
3. Menu → **Google Auth Platform** (or *OAuth consent screen*) → Get started → app name `ClippingCartelHQ`, your
   support email → Audience **External** → Create. Then **Audience → Publish app** (status "In production").
   This matters: in "Testing" the connection expires every 7 days. No Google verification is needed for your own use.
4. **Clients → Create client** → type **Web application** → under *Authorised redirect URIs* add
   `https://developers.google.com/oauthplayground` → Create. Keep this page open (Client ID + Client secret).
5. Open https://developers.google.com/oauthplayground → gear icon ⚙ (top right) → tick **Use your own OAuth
   credentials** → paste the Client ID and Client secret.
6. Left box "Input your own scopes": paste
   `https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly`
   → **Authorize APIs** → pick your Google account → **choose the ClippingCartelHQ channel** → if Google says
   "hasn't verified this app": **Advanced → Go to ClippingCartelHQ** → Allow.
7. Step 2 → **Exchange authorization code for tokens** → copy the **Refresh token**.
8. GitHub secrets: `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN`.

Afterwards: Claude checks the channel name; test-mode uploads are private. **Public** uploads need Google's
free YouTube API audit (unaudited projects are forced to private); Claude prepares the form answers for you.

## 3. Instagram (Instagram API with Instagram Login, no Facebook Page needed)
1. Instagram app → profile → ☰ → **Settings → Account type and tools → Switch to professional account** →
   Creator (skip if already professional). The account must be public.
2. Go to https://developers.facebook.com → log in (a Meta developer login is required; the app is private and is
   not shown on your profile) → **My Apps → Create app** → use case **Other** → type **Business** → name
   `ClippingCartelHQ` → Create.
3. On the app: **Instagram → Set up** → **API setup with Instagram login** → section **Generate access tokens**
   → **Add account** → log in as the ClippingCartelHQ Instagram account → Allow.
   (If asked to accept a tester invite: Instagram app → Settings → *Website permissions → Apps and websites →
   Tester invites* → Accept.)
4. Press **Generate token** next to the account → copy it.
5. GitHub secret: `IG_ACCESS_TOKEN`.

Afterwards: Claude checks the account name. The token lasts 60 days; the bot renews it every week by itself and keeps
the renewed token in the private Supabase table (not in GitHub). Instagram has no private posts, so nothing is posted
until you approve the live test. UNVERIFIED until that test: whether Meta allows publishing from an app in
development mode without App Review (Meta's docs don't say clearly). If it refuses, Claude prepares the App Review.

## 4. Content Rewards account verification
Connecting accounts to Whop does not verify them for Content Rewards submissions.
contentrewards.com → profile → **Connected accounts** → add TikTok, Instagram, YouTube and X → follow each
verification (usually a code in the bio).

## 5. Campaign links (paste in chat)
- **TGR:** the campaign page link (`…/c/campaigns/<id>`). Hopvisor has no campaign named TGR.
- **The Content Rewards campaign you joined:** its campaign page link (the one sent was the app link).
- **TJR:** confirm you joined, and paste the 4 reference-file links. TJR stays paused until then.

## 6. TikTok (prepared, later): exact review requirements (TikTok developer docs, checked 2026-12-09)
**Route chosen: "Upload to inbox"** (`TIKTOK_MODE` default `inbox`, code ready in `publisher.TikTok.to_inbox`).
The bot sends the approved clip to your TikTok inbox; you tap the TikTok notification and press Post (within 24 h).
Why not fully automatic "Direct Post": TikTok's Direct Post audit requires an app screen where the user picks the
privacy level manually (no default), turns on comments/duet/stitch manually, sees the account nickname and a preview,
handles branded-content disclosure and sees TikTok's consent text before anything is sent, and it is not meant for
tools that upload to accounts a team manages. Unaudited Direct Post is private-only, max 5 users a day, and the
account itself must be private. A Telegram bot is unlikely to pass that audit.
What the inbox route still needs (all free):
1. A developer account at developers.tiktok.com (log in with the ClippingCartelHQ TikTok).
2. An app with: icon, description, category, **website URL, Terms of Service URL, Privacy Policy URL** (Claude
   will publish these as simple free GitHub Pages), products **Login Kit** + **Content Posting API**, scopes
   `user.info.basic` + `video.upload`, a redirect URL (Claude provides), and a short **demo video** of the flow.
3. Submit the app for review (TikTok approves the scopes; typically days). Then a one-time sign-in gives the
   refresh token (secret `TIKTOK_REFRESH_TOKEN`, with `TIKTOK_CLIENT_KEY` and `TIKTOK_CLIENT_SECRET`).

## 7. X (prepared, needs your approval: pay per use)
Code is ready (`publisher.X`). X API has no free posting tier; it is pay-per-use credits bought with a card
(docs.x.com, checked 2026-12-09):
- Post: **$0.015** each (a post containing a link costs $0.20: our posts contain no links).
- Media upload: price not listed (closest item "media metadata" $0.005).
- Reading a post's views: $0.005 per read. The bot reads X stats once a day for 30 days → about $0.15 per clip.
- Rough total: **about $0.20 per clip** posted and tracked. X gives $20 free credit after the first purchase.
Nothing is connected or bought until you say so. Steps when approved: developer.x.com (logged in as
ClippingCartelHQ) → Project + App → User authentication: *Read and write* → Keys and tokens → API Key + Secret,
Access Token + Secret → GitHub secrets `X_API_KEY`, `X_API_SECRET`, `X_ACCESS_TOKEN`, `X_ACCESS_SECRET`.

## Campaign submission: what stays manual
There is no confirmed public API for Content Rewards submissions. Whop's official submission endpoint needs a user
token and is not proven to cover Content Rewards campaigns. So after a clip goes live the bot sends you
**"📮 Submit now"** with the campaign page and the post link (open, paste, press ✅ Submitted). That is the one
remaining routine manual step; Claude will test the Whop API route with the first real post.

## Not used (owner decision 2026-12-09)
Postiz (paid) · Buffer (API can't upload video yet) · Cloudflare R2 (billing checkout) · GitHub storage (public).
