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
