# Tooling audit (2026-12-08)

Classes: **1** already installed and working · **2** installed/integrated now · **3** worth testing separately ·
**4** useful in the future · **5** do not use.

## Claude Code plugins / MCP
| Tool | Class | Verdict |
|---|---|---|
| code-review (official) | 1 | Installed via the environment setup script; also project skill `/review-change` + `code-reviewer` agent. |
| security-guidance (official) | 1 | Installed; reviews every commit. Found and we fixed: wildcard allowlist, guard bypasses, HLS SSRF/unbounded fetch. |
| Superpowers (obra/superpowers, v7.0.2, official marketplace) | 2 | Installed this session; added to the environment setup script and `enabledPlugins`. Skills verified loaded (TDD, systematic-debugging, verification-before-completion, writing-plans…). Overlaps our project skills; use its TDD/debugging discipline, keep our project-specific skills for procedures. |
| Context7 (upstash/context7) | 2 (needs key) | `.mcp.json` + `mcp.context7.com` allowed in the environment. Endpoint verified (resolved faster-whisper docs), but the **shared free quota is exhausted**: needs a free API key (owner creates at context7.com; save as an environment network secret for `mcp.context7.com`, header `Authorization: Bearer`). |
| Playwright | 1 / 4 | Pre-installed in the cloud container. No web UI exists yet → useful when a dashboard exists. Not used for logging into third-party sites. |
| claude-video-vision (jordanrendric) | 3 | Genuine, recent (last commit 2026-10-06). Lets Claude "watch" videos in a session (frames + transcript; Gemini/OpenAI or local Whisper). Overlaps our ffmpeg-frame QC; costs tokens per use. Try once for clip QC before adopting. |
| Agent Reach (fork) | 1 | Used on request for web/YouTube research. |

## Video / audio libraries
| Tool | Class | Verdict |
|---|---|---|
| ffmpeg | 1 | Core. Static build on Actions **segfaults on network input** → HLS sections now fetched in Python, ffmpeg only cuts local files. apt fallback if the static download fails. |
| yt-dlp | 1 | Metadata + downloads for permitted sources. YouTube blocked on GitHub (not bypassed). Fork `jlord42/yt-dlp` = upstream: not needed. |
| faster-whisper (base, int8 CPU) | 1 | Word timestamps, ~4× faster than openai-whisper with the same models. Hardened: no-VAD retry, no previous-text conditioning, audible-but-empty → retry. |
| openai/whisper | 5 | Same models, slower on CPU, needs PyTorch (~2 GB). No benefit over faster-whisper here. |
| OpenCV 4.x (Haar, YuNet, SFace) | 1 | Face detection + recognition (creator photo), webcam box, motion. `opencv-python-headless<5` (5.x dropped Haar). |
| numpy | 1 | Audio levels, frame maths. |
| PySceneDetect | 5 (for now) | Not needed: ffmpeg's built-in `scdet` gives the same scene-change times with no new dependency (100 cuts found in 20 min of a real VOD). Revisit only if scdet proves too coarse. |
| pyannote.audio (speaker diarisation) | 4 | For two-person podcasts (active-speaker framing). Needs PyTorch, gated Hugging Face models + token, GPU for speed → local/worker machine. |
| Silero VAD | 1 | Already inside faster-whisper (`vad_filter`). |
| YAMNet / laughter detection | 4 | Better "laughter/reaction" signal; TensorFlow, heavy. After real performance data shows it matters. |
| Chromaprint (audio fingerprint) | 4 | Cross-platform duplicate detection (same moment on Twitch and YouTube). Needed once two platforms feed one campaign. |
| LLM scoring (e.g. Claude Haiku API) | 4 (needs approval) | Would add real "understanding" to clip scoring and captions. Paid per call (small) and needs an API key: owner decision. |

## Integrated in production code this session
- `viral.py`: sentence-aligned moment candidates, 0-100 score with breakdown, reasons, hook, overlap dedupe.
- HLS section fetcher with SSRF guard (`public_get`, `hls_segments`, `hls_section`).
- Templates: `fit` added; `auto` uses split only with a creator face photo.

## 2026-12-08 additions
- **ffmpeg `scdet`** (class 2): scene changes for visual intelligence (`clipper.scene_changes`). Verified on real footage.
- **Speaker diarisation** (pyannote, class 4): right tool for two-person podcasts; needs PyTorch, a gated Hugging Face
  model + token and ideally a GPU → worker/home machine. Today `full` crops on the largest face; two-person and
  active-speaker framing are not built.
- **Audio event detection** (YAMNet/PANNs laughter, class 4): heavy. Today: laughter words + loudness jumps.

## 2026-12-09: publishing, submission, infrastructure (verified against vendor docs this day)
| Tool / service | Class | Verdict |
|---|---|---|
| Postiz Cloud public API | 2 (needs owner's OK, $29/mo) | `POST /public/v1/upload` + `POST /public/v1/posts` (`type: now`), `GET /integrations`; 30 post-creations/hour; API on every paid plan (Standard $29, 5 channels, 7-day trial). TikTok `DIRECT_POST`, YouTube title/visibility, Instagram reels, X all supported. Built as `publisher.Postiz`. No per-post stats in the public API → views come from direct APIs. UNVERIFIED until a key exists: the `GET /posts` shape used to read `releaseURL`. |
| Postiz self-hosted (AGPL) | 4 | Free but needs an always-on server plus our own approved TikTok/YouTube apps: no gain over direct APIs. |
| YouTube Data API v3 `videos.insert` | 2 | Built (`publisher.YouTube`). Free quota. Unverified projects upload **private** until the API audit; consent screen must be "In production" or refresh tokens die in 7 days. |
| Instagram Graph API (Facebook Login, Page token) | 2 | Built (`publisher.Instagram`). Needs a professional account linked to a Facebook Page and a public video URL (clip store). Page tokens don't expire. 50-100 API posts/24 h. |
| X API v2 (pay-per-use) | 2 (paid per post) | Built (`publisher.X`): chunked `/2/media/upload/{initialize,append,finalize}` + `/2/tweets`, OAuth 1.0a (tokens don't expire; signer tested against X's documented example). ~$0.015/post. UNVERIFIED: OAuth 1.0a on the v2 media endpoints (docs show OAuth 2 examples). |
| TikTok Content Posting API | 2 (private until audit) | Built (`publisher.TikTok`): creator_info → init FILE_UPLOAD → PUT → status/fetch. Unaudited apps are forced to `SELF_ONLY`; `TIKTOK_AUDITED=1` repo variable after the audit. |
| Buffer API (GraphQL, all plans incl. Free since 2026-05-27) | 3 | Free option, but its roadmap lists video/binary upload and TikTok URL pulls as in progress. Test before building. |
| Whop `POST /api/v1/bounty_submissions` | 3 | Official submission endpoint; needs a **user** OAuth token with `bounty:submission:create` (account API keys can't submit). Built as `submit.whop_submit`, used when `whop_bounty_id` + `WHOP_USER_TOKEN` exist. Not yet proven that Content Rewards campaigns are Whop bounties. |
| Playwright (submission via browser) | 4 | Possible only with the owner's own logged-in session stored as a secret; selectors unknown until a campaign page is seen logged in; must stop at any CAPTCHA/MFA. Only if the Whop API route fails. |
| Supabase | 4 | Not needed yet: `state.json` committed each run is persistent and versioned. Worth it with a dashboard (free tier). Supabase MCP is connected to this project for when it is. |
| Vercel | 4 | Dashboard hosting once there are real earnings to show. Not a video worker. |
| Local / home worker | 4 (owner hardware) | Only for YouTube-only sources (GitHub IPs are bot-checked). `RUNNER=self-hosted` path exists, untested (BUGS #6). |
| Supabase Storage (private bucket) | 2 (free plan, needs owner's project + key) | Chosen clip store: free 1 GB, 50 MB/file, 5 GB egress/month; private buckets, signed URLs via `POST /storage/v1/object/sign`. Built as `publisher.Store` (plain REST, no SDK). Free projects pause after 1 week of inactivity (hourly runs should keep it active: UNVERIFIED that storage calls count). |
| Cloudflare R2 | 5 for now | 10 GB free, but enabling it goes through a billing checkout: needs the owner's approval to add a card. |
| GitHub release assets / branches | 5 | Public in this repo: never used for clips (replaced 2026-12-09 before merge). |
