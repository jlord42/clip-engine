"""Clip engine: find the most re-watched moments of your campaign streamers,
make them vertical with burned-in captions, and send them to Telegram for approval.

Run once per scheduled job (Windows Task Scheduler or GitHub Actions). State lives in state.json.
Keys come from environment variables or a local .env file (KEY=value lines).
"""
import hashlib
import itertools
import json
import os
import pathlib
import re
import subprocess
import time
import datetime as dt

import requests

import publisher
import submit
import viral

ROOT = pathlib.Path(__file__).parent
if (ROOT / ".env").exists():
    for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
        k, sep, v = line.partition("=")
        if sep and not k.strip().startswith("#"):
            os.environ.setdefault(k.strip(), v.strip().strip('"'))
STATE = ROOT / "state.json"
WORK = ROOT / "work"
TG_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TG = f"https://api.telegram.org/bot{TG_TOKEN}"
CHAT = os.environ.get("TELEGRAM_CHAT_ID", "")
MAX_PER_RUN = int(os.environ.get("MAX_CLIPS_PER_RUN", "5"))
PREVIEW_ONLY = os.environ.get("PREVIEW_ONLY") == "1"  # make clips + preview images, send nothing, change no state
PREVIEW_CLIP_IDS = os.environ.get("PREVIEW_CLIP_IDS", "").split()  # preview only: re-render these Twitch clips
PREVIEW_LINK = os.environ.get("PREVIEW_LINK", "")  # preview only: clip this link/file...
PREVIEW_CAMPAIGN = os.environ.get("PREVIEW_CAMPAIGN", "")  # ...under this campaign, even if it is paused


def load_state():
    if STATE.exists():
        return json.loads(STATE.read_text())
    return {"seen": [], "pending": {}, "done": {}, "tg_offset": 0}


def save_state(s):
    STATE.write_text(json.dumps(s, indent=1))


# ---------- Telegram ----------

def tg(method, **kw):
    r = requests.post(f"{TG}/{method}", timeout=300, **kw)
    r.raise_for_status()
    return r.json()["result"]


LINK = re.compile(r"https?://\S+")
LINK_DAYS = 3  # a pasted link is clipped for this long, then dropped


def ask_campaign(s, url, layout, campaigns, reply_to):
    """Someone pasted a link: ask which campaign it is for, with one button per campaign."""
    lk = hashlib.md5(url.encode()).hexdigest()[:10]
    s.setdefault("asks", {})[lk] = {"url": url, "layout": layout}
    buttons = [[{"text": c["name"], "callback_data": f"c:{lk}:{i}"}] for i, c in enumerate(campaigns)]
    tg("sendMessage", data={"chat_id": CHAT, "reply_to_message_id": reply_to, "text": "Which campaign is this for?",
                            "reply_markup": json.dumps({"inline_keyboard": buttons})})


def handle_telegram(s, campaigns):
    """Read what happened in the chat since the last run: pasted links, campaign picks, approve/reject presses.
    Only your own chat counts."""
    updates = tg("getUpdates", data={"offset": s["tg_offset"], "timeout": 0,
                                     "allowed_updates": json.dumps(["callback_query", "message"])})
    counts = {"messages": 0, "presses": 0, "approved": 0, "rejected": 0, "stale": 0}
    for u in updates:
        s["tg_offset"] = u["update_id"] + 1
        msg = u.get("message")
        if msg and str(msg["chat"]["id"]) == CHAT:
            counts["messages"] += 1
            text = msg.get("text", "")
            to = str((msg.get("reply_to_message") or {}).get("message_id", ""))
            # A reply to the "new caption?" prompt, or a link-free reply to a clip, is a new caption. A pasted link
            # is always a link to clip, even when Telegram attached it as a reply.
            if text and (key := s.get("edits", {}).pop(to, None) or (not LINK.search(text) and next(
                    (k for k, p in s["pending"].items() if str(p.get("msg_id")) == to), None))):
                if key in s["pending"]:  # a reply to a clip (or to its "new caption?" prompt) = the new caption
                    item = s["pending"][key]
                    tags = " ".join(next((c.get("tags", []) for c in campaigns if c["name"] == item["campaign"]), []))
                    item["caption"] = f"{text.strip()}\n\n{tags}".strip()
                    if key in s.get("clips", {}):
                        s["clips"][key]["hook"] = text.strip()
                    tg("sendMessage", data={"chat_id": CHAT, "reply_to_message_id": msg["message_id"],
                                            "text": f"✏️ Caption updated. It will be posted as:\n\n{item['caption']}"})
                save_state(s)
                continue
            layout = next((w for w in ("full", "split", "fit") if re.search(rf"\b{w}\b", LINK.sub("", text), re.I)), None)
            for url in LINK.findall(text):
                ask_campaign(s, url, layout, campaigns, msg["message_id"])
        q = u.get("callback_query")
        if q and str(q["message"]["chat"]["id"]) == CHAT:
            counts["presses"] += 1
            try:
                tg("answerCallbackQuery", data={"callback_query_id": q["id"]})  # stops the spinner
            except Exception:
                pass  # Telegram refuses queries older than a few minutes; harmless
            kind, _, rest = q["data"].partition(":")
            if kind == "c":  # campaign picked for a pasted link
                lk, _, i = rest.partition(":")
                ask = s.get("asks", {}).pop(lk, None)
                if ask and i.isdigit() and int(i) < len(campaigns):
                    name = campaigns[int(i)]["name"]
                    s.setdefault("links", []).append({**ask, "campaign": name, "added": time.time()})
                    tg("sendMessage", data={"chat_id": CHAT, "reply_to_message_id": q["message"]["message_id"],
                                            "text": f"📥 Queued for {name}. Clips come on the next run (within the hour)."})
            elif kind == "sb":  # owner confirms a campaign submission done by hand
                if submit.mark_submitted(s, rest):
                    tg("sendMessage", data={"chat_id": CHAT, "reply_to_message_id": q["message"]["message_id"],
                                            "text": "📮 Recorded as submitted."})
            elif kind == "ed" and rest in s["pending"]:  # edit caption: ask for the new text as a reply
                r = tg("sendMessage", data={"chat_id": CHAT, "reply_to_message_id": q["message"]["message_id"],
                                            "text": "✏️ Reply to this message with the new caption (first line of the post; "
                                                    "the campaign's hashtags are kept).",
                                            "reply_markup": json.dumps({"force_reply": True})})
                s.setdefault("edits", {})[str((r or {}).get("message_id", ""))] = rest
            elif kind == "rd" and (item := s["pending"].pop(rest, None)):  # redo: same moment, next template
                counts["rejected"] += 1
                s["done"][rest] = {**item, "status": "redo"}
                if rest in s.get("clips", {}):
                    s["clips"][rest]["status"] = "redo"
                publisher.drop(rest)
                if m := item.get("moment"):
                    order = ["split", "full", "fit"]
                    nxt = order[(order.index(item.get("layout")) + 1) % 3] if item.get("layout") in order else "full"
                    m = {**m, "layout": nxt, "id": f"{m['id'].split('#')[0]}#redo-{nxt}"}
                    s.setdefault("redo", []).append({"campaign": item["campaign"], "moment": m})
                    tg("sendMessage", data={"chat_id": CHAT, "reply_to_message_id": q["message"]["message_id"],
                                            "text": f"🔁 Re-making it with the {nxt} template on the next run."})
            elif kind in ("ok", "no") and (item := s["pending"].pop(rest, None)):  # approve / reject a clip
                approved = kind == "ok"
                counts["approved" if approved else "rejected"] += 1
                s["done"][rest] = {**item, "status": "approved" if approved else "rejected"}
                if rest in s.get("clips", {}):
                    s["clips"][rest]["status"] = s["done"][rest]["status"]
                if approved:  # approval is the go-ahead to publish: queue it for every platform the campaign allows
                    s.setdefault("publish", {})[rest] = {k: item[k] for k in ("campaign", "caption", "file_ref", "tg_file_id",
                                                                             "msg_id", "source", "platforms") if k in item}
                    s["publish"][rest].setdefault("campaign", "?")  # very old records may lack it: publishes nowhere
                    s["publish"][rest]["approved_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                    camp = next((c for c in campaigns if c["name"] == item.get("campaign")), {})
                    go = publisher.job_platforms(s["publish"][rest], camp)
                    where = ", ".join(publisher.NAMES[p] for p in go) or "nowhere (the campaign lists no platforms)"
                    tg("sendMessage", data={"chat_id": CHAT, "reply_to_message_id": q["message"]["message_id"],
                                            "text": f"✅ Approved for: {where}. Only these, nothing else. Live links "
                                                    f"come back here.\n\nCaption:\n\n{item['caption']}\n\n{item.get('checklist', '')}".strip()})
                else:
                    publisher.drop(rest)
            elif kind in ("ok", "no", "ed", "rd") and rest not in s["done"] and rest not in s["pending"]:
                counts["stale"] += 1
                tg("sendMessage", data={"chat_id": CHAT, "reply_to_message_id": q["message"]["message_id"],
                                        "text": "⚠️ That clip was replaced in a redo. Use the newer clips' buttons."})
            elif kind in ("ed", "rd") and rest in s["done"]:
                tg("sendMessage", data={"chat_id": CHAT, "reply_to_message_id": q["message"]["message_id"],
                                        "text": f"⚠️ That clip is already {s['done'][rest].get('status')}, so it can't be changed."})
        save_state(s)  # after each update, so a crash never replays it
    print("Telegram: " + ", ".join(f"{v} {k}" for k, v in counts.items()) + f"; {len(s['pending'])} clips awaiting approval")


# ---------- Twitch ----------

def twitch_headers():
    r = requests.post("https://id.twitch.tv/oauth2/token", timeout=30, data={  # body, not URL: keeps the secret out of error text
        "client_id": os.environ["TWITCH_CLIENT_ID"],
        "client_secret": os.environ["TWITCH_CLIENT_SECRET"],
        "grant_type": "client_credentials"})
    r.raise_for_status()
    return {"Client-Id": os.environ["TWITCH_CLIENT_ID"],
            "Authorization": f"Bearer {r.json()['access_token']}"}


TS = "%Y-%m-%dT%H:%M:%SZ"


def clip_pages(params, headers, pages=10, keep=lambda c: True):
    """All clips matching `params` from Twitch's /clips, following the page cursor (100 per page, up to `pages`)."""
    params, clips = {**params, "first": 100}, []
    for _ in range(pages):
        r = requests.get("https://api.twitch.tv/helix/clips", params=params, headers=headers, timeout=30)
        r.raise_for_status()
        page = r.json()
        clips += [c for c in page["data"] if keep(c)]
        params["after"] = page.get("pagination", {}).get("cursor")
        if not params["after"]:
            break
    return sorted(clips, key=lambda c: -c["view_count"])


def top_clips(login, hours, headers):
    users = requests.get("https://api.twitch.tv/helix/users", params={"login": login},
                         headers=headers, timeout=30).json().get("data", [])
    if not users:
        print(f"Twitch user not found: {login}")
        return []
    now = dt.datetime.now(dt.timezone.utc)
    clips = clip_pages({"broadcaster_id": users[0]["id"], "started_at": (now - dt.timedelta(hours=hours)).strftime(TS),
                        "ended_at": now.strftime(TS)}, headers)
    print(f"Twitch {login}: {len(clips)} clips in the last {hours}h, top views {clips[0]['view_count'] if clips else 0}")
    return clips


def twitch_seconds(duration):
    """Twitch durations look like '3h2m1s'."""
    return sum(int(n) * {"h": 3600, "m": 60, "s": 1}[u] for n, u in re.findall(r"(\d+)([hms])", duration))


def vod_clips(vod_id, headers):
    """Clips viewers made from one past stream (a VOD link like twitch.tv/videos/123), most viewed first."""
    r = requests.get("https://api.twitch.tv/helix/videos", params={"id": vod_id}, headers=headers, timeout=30)
    r.raise_for_status()
    if not r.json()["data"]:
        print(f"Twitch VOD not found (deleted or expired?): {vod_id}")
        return []
    v = r.json()["data"][0]
    start = dt.datetime.fromisoformat(v["created_at"].replace("Z", "+00:00"))
    clips = clip_pages({"broadcaster_id": v["user_id"], "started_at": start.strftime(TS),  # people clip VODs
                        "ended_at": dt.datetime.now(dt.timezone.utc).strftime(TS)},  # after the stream too
                       headers, keep=lambda c: c.get("video_id") == vod_id)
    print(f"Twitch VOD {vod_id} ({twitch_seconds(v['duration']) // 60} min): {len(clips)} clips, "
          f"top views {clips[0]['view_count'] if clips else 0}")
    return clips


# ---------- Captions + render ----------

_model = None


def transcribe(path, language="en"):
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        _model = WhisperModel(os.environ.get("WHISPER_MODEL", "base"), device="cpu", compute_type="int8")
    # Decode with ffmpeg ourselves: faster-whisper's own decoder (PyAV) breaks across versions.
    import numpy as np
    pcm = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
                         capture_output=True).stdout  # no audio track -> ffmpeg fails with empty output
    audio = np.frombuffer(pcm, np.float32)
    if not audio.size:
        return []  # clip has no sound: send it without captions
    def words(vad):
        segments, _ = _model.transcribe(audio, language=language, word_timestamps=True, vad_filter=vad,
                                          condition_on_previous_text=False)  # one bad stretch must not blank the rest
        return [{"word": w.word, "start": w.start, "end": w.end} for seg in segments for w in seg.words]
    dur = audio.size / 16000
    covered = lambda ws: (ws[-1]["end"] - ws[0]["start"]) / dur if ws else 0.0  # noqa: E731
    try:
        best = words(True)
    except Exception as e:  # faster-whisper crashes on some audio (BUGS #3): retry without its voice filter
        print(f"Transcription retry without VAD: {e}")
        best = []
    if covered(best) < 0.5:  # the voice filter can mistake game audio for silence and drop whole stretches
        try:
            alt = words(False)
            best = alt if len(alt) > len(best) else best
        except Exception as e:  # still failing: send the clip without captions rather than lose it
            print(f"Transcription failed without VAD too: {e}")
    level = 20 * np.log10(float(np.sqrt(np.mean(audio ** 2))) + 1e-9)  # dBFS: speech is roughly -30..-10
    print(f"Transcript: {len(best)} words covering {covered(best):.0%} of {dur:.0f}s, audio {level:.0f} dBFS")
    if not best and level > -35:  # clearly audible but nothing recognised: don't send it captionless, retry later
        raise RuntimeError(f"no words recognised in audible audio ({level:.0f} dBFS); will retry next run")
    return best


SENTENCE_END = re.compile(r"[.!?]$")
SWEAR = re.compile(r"\b(fuck|shit|bitch|bastard|cunt|dick|pussy|nigg|fag|retard|whore|slut)", re.I)  # not for captions


def hook_line(words, max_words=14):
    """The clip's best spoken line for the post caption: the first exclamation/question of 3+ words, else the
    first sentence of 4+ words, else the opening words. No AI cost."""
    sentences, cur = [], []
    for w in words:
        cur.append(w["word"].strip())
        if SENTENCE_END.search(cur[-1]):
            sentences.append(cur)
            cur = []
    sentences.append(cur)
    ok = [x for x in sentences if 3 <= len(x) <= max_words and not SWEAR.search(" ".join(x))]
    pick = next((x for x in ok if x[-1][-1:] in "!?"), None) or next((x for x in ok if len(x) >= 4), None) or []
    line = " ".join(pick).strip()  # "" = no clean line: the caller falls back to the campaign's caption
    return line[:1].upper() + line[1:]


def looks_like_stream_title(title):
    """Twitch clips inherit the stream's title ("🔴HELLO🔴SICK AF🔴NEW FORTNITE…") unless the clipper names them."""
    return len(title) > 45 or len(title.strip()) < 5 or bool(re.search(r"[\U0001F300-\U0001FAFF\u2600-\u27BF|]", title))


def ass_time(t):
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


# 1080x1920 layout: blurred backdrop, rounded webcam card on top, caption in the gap, gameplay band below.
# Margins keep clear of TikTok/Reels UI: top bar (~100px), sides (48px).
CARD_X, CARD_Y, CARD_W = 48, 100, 984   # webcam card; its height follows the webcam's shape
CARD_H_MIN, CARD_H_MAX = 420, 760


def card_height(cam):
    """Card height that shows the whole webcam box (x, y, w, h) at full card width."""
    return int(min(CARD_H_MAX, max(CARD_H_MIN, CARD_W * cam[3] / cam[2]))) // 2 * 2


def caption_y(card_h):
    return CARD_Y + card_h + 60   # caption centre, in the gap between card and gameplay


def seam(card_h):
    return CARD_Y + card_h + 120  # gameplay band from here to the bottom


RADIUS, BORDER = 40, 6
ACCENT = (255, 150, 40)        # RGB: warm orange border + glow, like the reference clip
HIGHLIGHT = "&H0000E5FF&"      # ASS colour (&HAABBGGRR): yellow for the word being spoken


def censor(word):
    """F***ING: keeps the meaning, avoids platforms down-ranking swearing on screen."""
    return re.sub(r"[A-Za-z]+", lambda m: m[0][0] + "*" * (len(m[0]) - 1) if SWEAR.search(m[0]) else m[0], word)


def build_ass(words, cap_y=760, per_line=3, mask_swears=True):
    """Modern captions: Anton caps, 2-3 words at a time, spoken word in yellow, quick pop on each new line."""
    out = ["[Script Info]", "ScriptType: v4.00+", "PlayResX: 1080", "PlayResY: 1920", "WrapStyle: 2", "",
           "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, "
           "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV",
           "Style: Default,Anton,80,&H00FFFFFF,&H00000000,&H96000000,0,1,6,3,5,60,60,0", "",
           "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for i in range(0, len(words), per_line):
        chunk = words[i:i + per_line]
        clean = [w["word"].strip().upper().replace("{", "(").replace("}", ")").replace("\\", "") for w in chunk]
        clean = [censor(t) for t in clean] if mask_swears else clean
        for j, w in enumerate(chunk):
            end = chunk[j + 1]["start"] if j + 1 < len(chunk) else w["end"]
            pop = r"\fscx80\fscy80\t(0,90,\fscx100\fscy100)" if j == 0 else ""
            text = " ".join(f"{{\\c{HIGHLIGHT}}}{t}{{\\c&H00FFFFFF&}}" if k == j else t for k, t in enumerate(clean))
            out.append(f"Dialogue: 0,{ass_time(w['start'])},{ass_time(max(end, w['start'] + 0.05))},Default,,0,0,0,,"
                       f"{{\\an5\\pos(540,{cap_y}){pop}}}{text}")
    return "\n".join(out) + "\n"


def card_assets(folder, h):
    """Rounded-corner mask for the webcam card, plus a full-frame border ring + soft glow overlay."""
    import cv2
    import numpy as np
    mask_p, frame_p = folder / f"card_mask_{h}.png", folder / f"card_frame_{h}.png"
    if mask_p.exists() and frame_p.exists():
        return mask_p.name, frame_p.name
    x, y, w = CARD_X, CARD_Y, CARD_W
    yy, xx = np.mgrid[0:1920, 0:1080].astype(np.float32)
    qx = np.abs(xx - (x + w / 2)) - (w / 2 - RADIUS)
    qy = np.abs(yy - (y + h / 2)) - (h / 2 - RADIUS)
    sd = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - RADIUS  # <0 inside
    inside = np.clip(0.5 - sd, 0, 1)
    ring = np.clip(BORDER / 2 + 0.5 - np.abs(sd + BORDER / 2), 0, 1)
    glow = np.where(sd > 0, np.exp(-sd / 16) * 0.6, 0)
    alpha = np.maximum(ring, glow)
    rgba = np.zeros((1920, 1080, 4), np.uint8)
    rgba[..., 0], rgba[..., 1], rgba[..., 2] = ACCENT[2], ACCENT[1], ACCENT[0]  # OpenCV is BGR
    rgba[..., 3] = (alpha * 255).astype(np.uint8)
    cv2.imwrite(str(mask_p), (inside[y:y + h, x:x + w] * 255).astype(np.uint8))
    cv2.imwrite(str(frame_p), rgba)
    return mask_p.name, frame_p.name


class NotUsable(Exception):
    """Clip can't be made in the split layout (no matching webcam face, not gameplay...): skip it for good."""


def frame_size(src):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                          "-of", "csv=p=0", str(src)], capture_output=True, text=True, check=True).stdout
    w, h = out.strip().split(",")[:2]
    return int(w), int(h)


def pick_face(per_frame):
    """per_frame: face boxes (x, y, w, h) found in each sampled frame. A webcam face stays put, so return the
    box seen in the most frames (median of its matches), or None if no face shows up in at least 3 frames."""
    best = []
    for boxes in per_frame:
        for x, y, w, h in boxes:
            cx, cy = x + w / 2, y + h / 2
            hits = [min(fr, key=lambda b: abs(b[0] + b[2] / 2 - cx) + abs(b[1] + b[3] / 2 - cy)) for fr in per_frame if fr]
            hits = [b for b in hits if abs(b[0] + b[2] / 2 - cx) < w / 2 and abs(b[1] + b[3] / 2 - cy) < h / 2]
            if len(hits) > len(best):
                best = hits
    if len(best) < 3:
        return None
    return tuple(sorted(b[i] for b in best)[len(best) // 2] for i in range(4))


MODELS = {  # OpenCV Zoo face detector + face recogniser (Apache-2.0), downloaded once into models/
    "det": "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
    "rec": "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx",
}


def model_file(name):
    p = ROOT / "models" / MODELS[name].rsplit("/", 1)[1]
    if not p.exists():
        p.parent.mkdir(exist_ok=True)
        r = requests.get(MODELS[name], timeout=120)
        r.raise_for_status()
        p.write_bytes(r.content)
    return str(p)


class FaceMatcher:
    """Finds only the faces that match a reference photo (e.g. the campaign's streamer)."""
    THRESHOLD = 0.363  # SFace cosine-similarity cut-off recommended by OpenCV

    def __init__(self, photo):
        import cv2
        self.cv2 = cv2
        self.det = cv2.FaceDetectorYN.create(model_file("det"), "", (320, 320), 0.8)
        self.rec = cv2.FaceRecognizerSF.create(model_file("rec"), "")
        img = cv2.imread(str(photo))
        scale = 640 / max(img.shape[:2])  # the detector misses faces that fill a huge photo
        if scale < 1:
            img = cv2.resize(img, None, fx=scale, fy=scale)
        faces = self.faces(img)
        if not faces:
            raise RuntimeError(f"no face found in reference photo {photo}")
        self.ref = self.feature(img, max(faces, key=lambda f: f[2] * f[3]))

    def faces(self, img):
        self.det.setInputSize((img.shape[1], img.shape[0]))
        return [] if (f := self.det.detect(img)[1]) is None else list(f)

    def feature(self, img, face):
        return self.rec.feature(self.rec.alignCrop(img, face))

    def boxes(self, img):
        return [tuple(int(v) for v in f[:4]) for f in self.faces(img)
                if self.rec.match(self.ref, self.feature(img, f), self.cv2.FaceRecognizerSF_FR_COSINE) >= self.THRESHOLD]


_matchers = {}


def matcher_for(campaign):
    photo = campaign.get("face")
    if not photo:
        return None
    if not (ROOT / photo).exists():
        print(f"Reference photo {photo} missing: framing any webcam face instead")
        return None
    if photo not in _matchers:
        _matchers[photo] = FaceMatcher(ROOT / photo)
    return _matchers[photo]


def border_candidates(profile, start, stop, step, min_score=0.5, keep=5):
    """Still, straight edges walking out from the face: the strongest index of each run of scores >= min_score,
    nearest first."""
    out, run = [], []
    for i in range(start, stop, step):
        if profile[i] >= min_score:
            run.append(i)
        elif run:
            out.append(max(run, key=lambda j: profile[j]))
            run = []
    if run:
        out.append(max(run, key=lambda j: profile[j]))
    return out[:keep]


WEBCAM_SHAPES = (16 / 9, 4 / 3)  # webcams are almost always one of these


def shape_error(w, h):
    import math
    return min(abs(math.log((w / max(h, 1)) / r)) for r in WEBCAM_SHAPES)


def webcam_rect(grays, face, W, H):
    """The webcam overlay's box. Its borders stay put while gameplay moves, so collect still straight edges around
    the face, then pick the combination that makes the most webcam-shaped rectangle (16:9 / 4:3). A side with no
    edge is inferred from that shape, or estimated from the face size."""
    import cv2
    import itertools
    import numpy as np
    still = np.mean([cv2.Canny(g, 60, 160) > 0 for g in grays], axis=0) >= 0.75
    still = cv2.dilate(still.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0  # tolerate 1px jitter
    fx, fy, fw, fh = face
    cols = still[max(0, fy - fh):min(H, fy + 2 * fh), :].mean(axis=0)  # vertical lines beside the face
    rows = still[:, max(0, fx - fw // 2):min(W, fx + fw * 3 // 2)].mean(axis=1)  # horizontal lines above/below
    reach = 6
    sides = [border_candidates(cols, fx - 1, max(-1, fx - reach * fw), -1) + [None],
             border_candidates(cols, fx + fw, min(W, fx + fw + reach * fw), 1) + [None],
             border_candidates(rows, fy - 1, max(-1, fy - reach * fh), -1) + [None],
             border_candidates(rows, fy + fh, min(H, fy + fh + reach * fh), 1) + [None]]
    best = None
    for combo in itertools.product(*(enumerate(c) for c in sides)):
        (li, l), (ri, r), (ti, t), (bi, b) = combo
        x0 = l + 3 if l is not None else (0 if fx < reach * fw else max(0, fx - int(1.4 * fw)))
        x1 = r - 3 if r is not None else (W if W - fx - fw < reach * fw else min(W, fx + int(2.4 * fw)))
        y0 = t + 3 if t is not None else (0 if fy < reach * fh else max(0, fy - fh))
        y1 = b - 3 if b is not None else (H if H - fy - fh < reach * fh else min(H, fy + 3 * fh))
        if t is not None and b is not None and (l is None) != (r is None):  # one side missing: infer it from 16:9
            w = int((y1 - y0) * 16 / 9)
            x0, x1 = (max(0, x1 - w), x1) if l is None else (x0, min(W, x0 + w))
        if x1 - x0 < fw * 2 or y1 - y0 < fh * 2:
            continue
        cost = shape_error(x1 - x0, y1 - y0) + 0.25 * [l, r, t, b].count(None) + 0.03 * (li + ri + ti + bi)
        if best is None or cost < best[0]:
            best = (cost, (x0, y0, x1 - x0, y1 - y0))
    return best[1] if best else (max(0, fx - fw), max(0, fy - fh), min(W, 3 * fw), min(H, 3 * fh))


def fit_card(rect, face, W, H):
    """Trim the webcam box to a shape the card can show (only for very tall/wide boxes), keeping the face in."""
    x, y, w, h = rect
    ch = card_height(rect)
    want = CARD_W / ch  # width / height the card shows
    if w / h > want:  # too wide: trim sides around the face
        nw = h * want
        x = min(max(x, face[0] + face[2] / 2 - nw / 2), x + w - nw)
        w = nw
    elif w / h < want:  # too tall: trim top/bottom around the face
        nh = w / want
        y = min(max(y, face[1] + face[3] / 2 - nh / 2), y + h - nh)
        h = nh
    return tuple(int(v) // 2 * 2 for v in (x, y, w, h))


def motion(grays, cam):
    """How much the picture outside the webcam changes between frames, 0-255. Menus and lobbies sit near 0."""
    import numpy as np
    x, y, w, h = cam
    keep = np.ones(grays[0].shape, bool)
    keep[y:y + h, x:x + w] = False
    diffs = [np.abs(a.astype(np.int16) - b.astype(np.int16))[keep].mean() for a, b in zip(grays, grays[1:])]
    return float(np.median(diffs)) if diffs else 0.0


def analyse(src, W, H, matcher, preview):
    """Find the webcam box around the (matching) face and score the gameplay's motion. Saves a preview frame."""
    import cv2
    frames = WORK / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    for f in frames.glob("*.png"):
        f.unlink()
    subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(src), "-vf", "fps=1", "-frames:v", "8",
                    str(frames / "f%02d.png")], check=True)
    imgs = [cv2.imread(str(f)) for f in sorted(frames.glob("*.png"))]
    grays = [cv2.cvtColor(i, cv2.COLOR_BGR2GRAY) for i in imgs]
    if matcher:
        per_frame = [matcher.boxes(img) for img in imgs]
    else:
        det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        per_frame = [[tuple(int(v) for v in b) for b in det.detectMultiScale(g, 1.1, 6, minSize=(H // 20, H // 20))]
                     for g in grays]
    face = pick_face(per_frame)
    cam = fit_card(webcam_rect(grays, face, W, H), face, W, H) if face else None
    score = motion(grays, cam) if cam else motion(grays, (0, 0, 0, 0))
    view = imgs[len(imgs) // 2].copy()
    if face:
        cv2.rectangle(view, face[:2], (face[0] + face[2], face[1] + face[3]), (0, 255, 0), 3)
    if cam:
        cv2.rectangle(view, cam[:2], (cam[0] + cam[2], cam[1] + cam[3]), (40, 150, 255), 5)
    cv2.putText(view, f"motion {score:.1f}", (20, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (0, 0, 255), 4)
    preview.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(preview), cv2.resize(view, (960, int(960 * H / W))))
    biggest = [max(fr, key=lambda b: b[2] * b[3]) for fr in per_frame if fr]
    big = [b for b in biggest if b[2] >= W * 0.08]  # a person filling the shot, not a thumbnail or small webcam
    centres = sorted(b[0] + b[2] / 2 for b in big)
    face_x = centres[len(centres) // 2] if len(big) * 2 >= len(imgs) else None  # for the full-screen crop
    return cam, score, face_x


MAX_STRETCH = 0.02  # never squash or stretch any part of the picture by more than 2%


def check_stretch(part, src_w, src_h, out_w, out_h):
    ratio = (out_w / src_w) / (out_h / src_h)
    if abs(ratio - 1) > MAX_STRETCH:
        raise ValueError(f"{part} would be {'stretched' if ratio > 1 else 'squashed'} {abs(ratio - 1):.0%}")


def check_output(path):
    """Every clip must be a phone-shaped 1080x1920 (9:16) video with square pixels, or it is not sent."""
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,sample_aspect_ratio", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True).stdout.strip().split(",")
    if out[:2] != ["1080", "1920"] or out[2:3] not in (["1:1"], ["N/A"]):
        raise ValueError(f"output is {out}, expected 1080x1920 with square pixels")


def render(src, ass, dst, cam):
    """Webcam box `cam` (x, y, w, h in source pixels) in a rounded glowing card on top, gameplay centre below."""
    folder = pathlib.Path(ass).resolve().parent
    x, y, w, h = cam
    cx, cy, cw, ch = CARD_X, CARD_Y, CARD_W, card_height(cam)
    check_stretch("webcam card", w, h, cw, ch)
    mask, frame = card_assets(folder, ch)
    top = seam(ch)
    gh = 1920 - top
    graph = ("[0:v]split=3[a][b][c];"
             "[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=30:3,eq=brightness=-0.3[bg];"
             f"[b]crop={w}:{h}:{x}:{y},scale={cw}:{ch},format=rgba[cam];[1:v]format=gray[m];"
             "[cam][m]alphamerge=shortest=1[card];"
             f"[c]crop=ih*1080/{gh}:ih,scale=1080:{gh}[game];"
             f"[bg][game]overlay=0:{top}[l1];[l1][card]overlay={cx}:{cy}[l2];[l2][2:v]overlay=0:0:shortest=1,"
             f"ass={pathlib.Path(ass).name}:fontsdir=../fonts,format=yuv420p,setsar=1[v]")  # relative paths: "C:\..." breaks filters
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(pathlib.Path(src).resolve()),
                    "-loop", "1", "-i", mask, "-loop", "1", "-i", frame, "-filter_complex", graph,
                    "-map", "[v]", "-map", "0:a?", "-shortest", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",  # same loudness for every clip (TikTok/Reels ~-14 LUFS)
                    "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(pathlib.Path(dst).resolve())],
                   check=True, cwd=folder)


FULL_CAPTION_Y = 1250  # full-screen template: lower middle, above TikTok/Reels' bottom text and buttons


def render_fit(src, ass, dst, W, H):
    """Whole frame, nothing cropped (screen shares, charts, desktops): source scaled to full width over a blurred
    copy of itself, captions under it."""
    folder = pathlib.Path(ass).resolve().parent
    fh = int(1080 * H / W) // 2 * 2
    check_stretch("whole frame", W, H, 1080, fh)
    graph = ("[0:v]split[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
             "boxblur=30:3,eq=brightness=-0.3[bg];"
             f"[b]scale=1080:{fh}[fg];[bg][fg]overlay=0:(H-h)/2,"
             f"ass={pathlib.Path(ass).name}:fontsdir=../fonts,format=yuv420p,setsar=1[v]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(pathlib.Path(src).resolve()), "-filter_complex", graph,
                    "-map", "[v]", "-map", "0:a?", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "24", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
                    str(pathlib.Path(dst).resolve())], check=True, cwd=folder)


def render_full(src, ass, dst, x, w, h):
    """Full-screen vertical template (vlogs, IRL, talking): a 9:16 slice of the frame at x, captions low-centre."""
    folder = pathlib.Path(ass).resolve().parent
    check_stretch("full frame", w, h, 1080, 1920)
    graph = f"[0:v]crop={w}:ih:{x}:0,scale=1080:1920,ass={pathlib.Path(ass).name}:fontsdir=../fonts,format=yuv420p,setsar=1[v]"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(pathlib.Path(src).resolve()), "-filter_complex", graph,
                    "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",  # same loudness for every clip (TikTok/Reels ~-14 LUFS)
                    "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(pathlib.Path(dst).resolve())],
                   check=True, cwd=folder)


# ---------- YouTube ----------

def run(cmd):
    """Run a command; on failure raise with the end of its error output so logs say why."""
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"{cmd[0]} failed: {r.stderr.strip()[-400:]}")
    return r.stdout


def ytdlp_json(*args):
    return json.loads(run(["yt-dlp", "-J", "--no-warnings", *args]))


def peak_windows(heatmap, n=3, length=45):
    """The n most re-watched moments (YouTube's 'most replayed' graph) as non-overlapping (start, end) windows."""
    picks = []
    for h in sorted(heatmap, key=lambda h: -h["value"]):
        start = max(0, (h["start_time"] + h["end_time"]) / 2 - length / 2)
        if all(abs(start - p) >= length for p in picks):
            picks.append(start)
        if len(picks) == n:
            break
    return [(round(p), round(p + length)) for p in picks]


def youtube_moments(channel, campaign):
    cutoff = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=campaign.get("hours", 48))).strftime("%Y%m%d")
    for tab in ("videos", "streams"):
        try:
            entries = ytdlp_json("--flat-playlist", "--playlist-end", "5", f"{channel.rstrip('/')}/{tab}")["entries"]
        except Exception:
            continue  # channel has no such tab
        for e in entries:
            try:
                v = ytdlp_json(f"https://www.youtube.com/watch?v={e['id']}")
            except Exception as err:  # one unreadable video must not stop the channel
                print(f"Skipped video {e['id']}: {err}")
                continue
            if v.get("upload_date", "0") < cutoff:
                continue
            # shortcut: videos without a 'most replayed' graph yet (too new or too few views) are skipped
            for a, b in peak_windows(v.get("heatmap") or [], campaign.get("per_video", 3), campaign.get("clip_seconds", 45)):
                yield {"id": f"yt:{v['id']}@{a}", "url": v["webpage_url"], "title": v["title"],
                       "who": v.get("channel", ""), "views": v.get("view_count") or 0, "section": (a, b)}


def loudness_heatmap(path):
    """Per-second loudness (5 s smoothed) in the same shape as YouTube's 'most replayed' graph, for videos with
    no viewer data: shouting, laughing and hype are the usual best moments."""
    out = subprocess.run(["ffmpeg", "-nostats", "-loglevel", "error", "-i", str(path), "-vn", "-af",
                          "aresample=8000,asetnsamples=8000,astats=metadata=1:reset=1,"
                          "ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-", "-f", "null", "-"],
                         capture_output=True, text=True).stdout
    levels = [max(-90.0, float(v)) if v[-3:] != "inf" else -90.0 for v in re.findall(r"RMS_level=(\S+)", out)]
    smooth = [sum(levels[max(0, i - 2):i + 3]) / len(levels[max(0, i - 2):i + 3]) for i in range(len(levels))]
    return [{"start_time": i, "end_time": i + 1, "value": v} for i, v in enumerate(smooth)]


def scene_changes(video):
    """Times (s) where the picture changes sharply: ffmpeg's scdet on a small, 5 fps copy (cheap; no extra library)."""
    out = subprocess.run(["ffmpeg", "-nostats", "-i", str(video), "-an", "-vf", "fps=5,scale=320:-2,scdet=threshold=12",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    return [float(t) for t in re.findall(r"lavfi\.scd\.time: ([0-9.]+)", out)]


def ranked_moments(audio, campaign, video=None):
    """Viral engine on a whole source: transcript + loudness (+ scene changes for gaming/entertainment when a video
    copy is available) -> distinct, scored, sentence-aligned moments. Falls back to loudness peaks without speech."""
    cat = viral.category(campaign.get("category"))
    lo, hi = viral.CATEGORIES[cat]["length"]
    n = campaign.get("max_clips_per_source", campaign.get("per_video", 3))
    loud = loudness_heatmap(audio)
    scenes = scene_changes(video) if video and cat in ("gaming", "entertainment") else []
    try:
        words = transcribe(audio, campaign.get("language", "en"))
    except Exception as e:  # unreadable speech: loudness still finds hype moments
        print(f"Source transcript failed ({e}); using loudness peaks")
        words = []
    found = viral.select_moments(words, loud, n=n, min_len=campaign.get("clip_min_seconds", lo),
                                 max_len=campaign.get("clip_max_seconds", hi), min_score=campaign.get("min_score", 0),
                                 keywords=campaign.get("keywords", ()), scenes=scenes, cat=cat) if words else []
    total = len(loud)
    print(f"Source scan ({cat}): {len(words)} words, {len(scenes)} scene changes, {len(found)} moments picked")
    if found:
        for f in found:
            a, b = viral.pad(f, total)
            print(f"Moment {a // 60}:{a % 60:02d}-{b // 60}:{b % 60:02d} score {f['score']} [{f['confidence']}] "
                  f"({f['reason']}): {f['hook'][:60]!r}")
            yield {"section": (a, b), **{k: f[k] for k in ("score", "parts", "penalties", "evidence", "confidence",
                                                        "basis", "reason", "hook", "category")}}
    else:
        for a, b in peak_windows(loud, n, campaign.get("clip_seconds", 45)):
            yield {"section": (a, b), "reason": "loudness peak (no usable speech)"}


MAX_SEGMENT_BYTES, MAX_SECTION_BYTES, MAX_SEGMENTS = 50 * 2**20, 3 * 2**30, 3000


def public_get(url, max_bytes=MAX_SEGMENT_BYTES, timeout=60):
    """GET an http(s) URL that resolves only to public addresses, streamed with a size cap. Playlist and segment
    URLs come from remote playlists, so they must not reach the runner's private network."""
    import ipaddress
    import socket
    import urllib.parse
    u = urllib.parse.urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError(f"refusing non-web URL {url[:80]}")
    for info in socket.getaddrinfo(u.hostname, u.port or (443 if u.scheme == "https" else 80)):
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global:
            raise ValueError(f"refusing non-public address {ip} for {u.hostname}")
    r = requests.get(url, timeout=timeout, stream=True, allow_redirects=False)
    r.raise_for_status()
    data = b""
    for chunk in r.iter_content(1 << 16):
        data += chunk
        if len(data) > max_bytes:
            raise ValueError(f"response over {max_bytes // 2**20} MB: {url[:80]}")
    return data


def hls_segments(url, depth=0):
    """[(segment url, start s, duration s)] of an HLS media playlist, plus its init segment URL (fMP4) if any.
    A master playlist is followed to its first variant."""
    lines = public_get(url, 5 * 2**20, 30).decode("utf-8", "replace").splitlines()
    if any(ln.startswith("#EXT-X-STREAM-INF") for ln in lines):
        if depth:
            raise ValueError("nested master playlists")
        return hls_segments(requests.compat.urljoin(url, next(ln for ln in lines if ln and not ln.startswith("#"))), 1)
    segs, init, t, dur = [], None, 0.0, None
    for ln in lines:
        if ln.startswith("#EXT-X-MAP:") and 'URI="' in ln:
            init = requests.compat.urljoin(url, ln.split('URI="', 1)[1].split('"', 1)[0])
        elif ln.startswith("#EXTINF:"):
            dur = float(ln[8:].split(",")[0])
        elif ln and not ln.startswith("#") and dur is not None:
            segs.append((requests.compat.urljoin(url, ln), t, dur))
            t, dur = t + dur, None
    return segs, init


def hls_section(url, a, b, dst):
    """Seconds a..b of an HLS stream: Python fetches only the segments covering them, ffmpeg cuts locally.
    (GitHub's static ffmpeg crashes when it opens network streams itself.)"""
    segs, init = hls_segments(url)
    segs = [sg for sg in segs if sg[1] + sg[2] > a and sg[1] < b]
    if not segs:
        raise RuntimeError(f"stream has no segments between {a}s and {b}s")
    if len(segs) > MAX_SEGMENTS:
        raise ValueError(f"{len(segs)} segments: over the {MAX_SEGMENTS} limit")
    raw = pathlib.Path(dst).with_suffix(".part.ts")
    raw.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    with open(raw, "wb") as f:
        for seg_url in ([init] if init else []) + [sg[0] for sg in segs]:
            data = public_get(seg_url)
            total += len(data)
            if total > MAX_SECTION_BYTES:
                raise ValueError("stream section over the download size limit")
            f.write(data)
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(max(0.0, a - segs[0][1])), "-i", str(raw),
         "-t", str(b - a), "-c", "copy", str(dst)])
    raw.unlink()


def stream_info(url, fmt):
    """yt-dlp's chosen single format for `url`: direct media URL and protocol (no download)."""
    info = ytdlp_json("-f", fmt, url)
    return info.get("url"), info.get("protocol", "")


def source_audio(entry, campaign):
    """Audio of a remote source for analysis, capped at max_source_minutes (processing-time limit)."""
    WORK.mkdir(exist_ok=True)
    audio = WORK / f"audio_{hashlib.md5(entry.encode()).hexdigest()[:10]}.m4a"
    if not audio.exists():
        minutes = campaign.get("max_source_minutes")
        url, proto = stream_info(entry, "ba/b")
        if minutes and proto.startswith("m3u8"):
            audio = audio.with_suffix(".mp4")
            hls_section(url, 0, int(minutes) * 60, audio)
        else:
            run(["yt-dlp", "-q", "--no-warnings", "-f", "ba/b", "-o", str(audio), entry])
    return audio


def video_moments(entry, campaign):
    """One "videos" entry: a local file or pattern (e.g. "inbox/*.mp4") or any link yt-dlp reads (YouTube, Kick,
    Google Drive...). YouTube's most-replayed graph (viewer signal) wins when there is one; otherwise the viral
    engine ranks moments from the transcript and loudness."""
    n, length = campaign.get("per_video", 3), campaign.get("clip_seconds", 45)
    if not entry.startswith("http"):
        for f in sorted(ROOT.glob(entry)):
            for mo in ranked_moments(f, campaign, video=f):
                yield {"id": f"file:{f.name}@{mo['section'][0]}", "url": str(f), "title": f.stem, "who": f.stem,
                       "views": None, **mo}
        return
    v = ytdlp_json(entry)
    meta = {"url": v.get("webpage_url", entry), "title": v.get("title", ""),
            "who": v.get("uploader") or v.get("channel") or "", "views": v.get("view_count")}
    if v.get("heatmap"):
        for a, b in peak_windows(v["heatmap"], n, length):
            yield {"id": f"url:{v.get('id', entry)}@{a}", **meta, "section": (a, b), "reason": "most replayed"}
        return
    video = None
    if viral.category(campaign.get("category")) in ("gaming", "entertainment") and campaign.get("max_source_minutes"):
        try:  # a small low-res copy is enough to find scene changes
            low, proto = stream_info(entry, "worst[height>=144]/worst")
            if proto.startswith("m3u8"):
                video = WORK / f"lowres_{hashlib.md5(entry.encode()).hexdigest()[:10]}.mp4"
                if not video.exists():
                    hls_section(low, 0, int(campaign["max_source_minutes"]) * 60, video)
        except Exception as e:
            print(f"No low-res copy for scene analysis ({e})")
            video = None
    for mo in ranked_moments(source_audio(entry, campaign), campaign, video):
        yield {"id": f"url:{v.get('id', entry)}@{mo['section'][0]}", **meta, **mo}


def checklist(campaign):
    """What to do with an approved clip: where to post and the campaign's rules."""
    lines = ["Post on: " + ", ".join(campaign["platforms"])] if campaign.get("platforms") else []
    return "\n".join(lines + [f"• {r}" for r in campaign.get("rules", [])])


# ---------- Pipeline ----------

JUST_CHATTING = "509658"  # Twitch category id


def as_moment(c):
    return {"id": c["id"], "url": c["url"], "title": c["title"], "who": c["broadcaster_name"],
            "views": c["view_count"], "section": None, "game_id": c.get("game_id"),
            "duration": c.get("duration"), "created_at": c.get("created_at")}


def twitch_moments(login, campaign, headers):
    yield from map(as_moment, top_clips(login, campaign.get("hours", 48), headers))


def download(m, dst):
    if not m["url"].startswith("http"):  # local file: cut the section straight out
        a, b = m["section"]
        run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(a), "-i", m["url"], "-t", str(b - a), "-c", "copy", str(dst)])
        return
    if m["section"]:
        url, proto = stream_info(m["url"], "b[height<=1080]/b")
        if proto.startswith("m3u8"):  # stream sections: fetch segments ourselves (see hls_section)
            hls_section(url, *m["section"], dst)
            return
    cmd = ["yt-dlp", "-q", "--no-warnings", "-f", "bv*[height<=1080]+ba/b", "--merge-output-format", "mp4", "-o", str(dst)]
    if m["section"]:
        a, b = m["section"]
        cmd += ["--download-sections", f"*{a}-{b}", "--force-keyframes-at-cuts"]
    run(cmd + [m["url"]])


def make_and_send(m, campaign, s):
    key = hashlib.md5(m["id"].encode()).hexdigest()[:12]  # Telegram button data is max 64 bytes
    WORK.mkdir(exist_ok=True)
    src, ass, dst = WORK / f"{key}.mp4", WORK / f"{key}.ass", WORK / f"{key}_v.mp4"
    if campaign.get("gameplay_only") and m.get("game_id") == JUST_CHATTING:
        raise NotUsable("Just Chatting, not gameplay")
    download(m, src)
    W, H = frame_size(src)
    cam, score, face_x = analyse(src, W, H, matcher_for(campaign), WORK / "previews" / f"{key}.jpg")
    if fixed := campaign.get("cam"):  # optional fixed webcam box as fractions of the frame: [x, y, w, h]
        box = tuple(int(f * d) for f, d in zip(fixed, (W, H, W, H)))
        cam = fit_card(box, (box[0] + box[2] // 2, box[1] + box[3] // 2, 1, 1), W, H)  # card shape: no stretching
    # Templates: "split" = webcam card over gameplay, "full" = full-screen vertical (vlogs),
    # "auto" = split when there's a webcam over moving gameplay, else full. A pasted link can override.
    layout = m.get("layout") or campaign.get("layout") or viral.CATEGORIES[viral.category(campaign.get("category"))]["layout"]
    if layout == "auto":  # a webcam over anything (gameplay, desktop, charts) -> split; no webcam -> full screen
        # Without a reference photo, "the face in a still box" can be an avatar on screen, so split needs one.
        layout = "split" if cam and campaign.get("face") else "full" if face_x is not None else "fit"
    print(f"{m['url']}: {layout}, webcam {cam}, motion {score:.1f}")
    if layout == "split":
        if not cam:
            raise NotUsable("streamer's face not on a webcam")
        if score < campaign.get("min_motion", 0):
            raise NotUsable(f"looks like a lobby/menu (motion {score:.1f})")
        words = transcribe(src, campaign.get("language", "en"))
        ass.write_text(build_ass(words, caption_y(card_height(cam)), mask_swears=campaign.get("mask_swears", True)))
        render(src, ass, dst, cam)
    elif layout == "fit":
        words = transcribe(src, campaign.get("language", "en"))
        fh = int(1080 * H / W) // 2 * 2
        ass.write_text(build_ass(words, min(1700, (1920 + fh) // 2 + 90), mask_swears=campaign.get("mask_swears", True)))
        render_fit(src, ass, dst, W, H)
    else:
        cw = min(W, H * 9 // 16) // 2 * 2
        x = int(min(max(0, (face_x or W / 2) - cw / 2), W - cw)) // 2 * 2
        words = transcribe(src, campaign.get("language", "en"))
        ass.write_text(build_ass(words, FULL_CAPTION_Y, mask_swears=campaign.get("mask_swears", True)))
        render_full(src, ass, dst, x, cw, H)
    check_output(dst)
    if "score" not in m and words:  # clips without a source-level score (e.g. Twitch clips) are scored here
        m.update(viral.score_window(viral.sentences(words), keywords=campaign.get("keywords", ()),
                                    cat=viral.category(campaign.get("category"))))
    if m.get("score", 100) < campaign.get("min_score", 0):
        raise NotUsable(f"score {m['score']} below min_score {campaign['min_score']}")
    headline = m["title"]
    if looks_like_stream_title(headline):
        hook = m.get("hook", "") if not SWEAR.search(m.get("hook", "")) else ""
        headline = (words and hook_line(words)) or hook or \
            campaign.get("fallback_caption", f"{campaign.get('creator') or m['who']} moment 😂")
    caption = f"{headline}\n\n{' '.join(campaign.get('tags', []))}".strip()
    if PREVIEW_ONLY:
        prev = WORK / "previews"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "2", "-i", str(dst), "-frames:v", "1",
                        "-vf", "scale=540:960", str(prev / f"{key}_final.jpg")], check=True)
        dst.replace(prev / f"{key}.mp4")
        for f in sorted((WORK / "frames").glob("*.png")):  # raw analysis frames, for tuning detection offline
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(f), str(prev / f"{key}_{f.stem}.jpg")])
        (prev / f"{key}.ass").write_text(ass.read_text())
        (prev / f"{key}.json").write_text(json.dumps({**m, "layout": layout, "cam": cam, "motion": score,
                                                          "post_caption": caption}, indent=1))
        return
    buttons = {"inline_keyboard": [[{"text": "✅ Approve", "callback_data": f"ok:{key}"},
                                    {"text": "❌ Reject", "callback_data": f"no:{key}"}],
                                   [{"text": "✏️ Edit caption", "callback_data": f"ed:{key}"},
                                    {"text": "🔁 Redo", "callback_data": f"rd:{key}"}]]}
    at = f" · from {m['section'][0] // 60}:{m['section'][0] % 60:02d}" if m["section"] else ""
    views = f" · {m['views']} views" if m["views"] is not None else ""
    span = f" · {m['section'][1] - m['section'][0]}s" if m["section"] else ""
    score = (f"\nScore {m['score']}/100 ({m.get('basis', 'rule-based')}, {m.get('confidence', '?')} confidence): "
             f"{m.get('reason', '')}") if "score" in m else ""
    allowed, where = publisher.distribution(campaign)
    rules = "\n".join(f"• {r}" for r in campaign.get("rules", []))
    info = (f"[{campaign['name']}] {campaign.get('creator') or m['who']}{views}{at}{span}\n\n{where}\n\n"
            f"Caption:\n{caption}" + (f"\n\nRestrictions:\n{rules}" if rules else "") + f"{score}\n\nSource: {m['url']}")
    with open(dst, "rb") as f:  # a video caption holds 1024 characters: the rest follows as a reply, never dropped
        sent = tg("sendVideo", files={"video": f}, data={
            "chat_id": CHAT, "caption": info if len(info) <= 1024 else info[:1000].rsplit("\n", 1)[0] + "\n(continued below)",
            "supports_streaming": "true", "reply_markup": json.dumps(buttons)}) or {}
    if len(info) > 1024:
        tg("sendMessage", data={"chat_id": CHAT, "reply_to_message_id": sent.get("message_id"), "text": info[:4096],
                                "allow_sending_without_reply": "true", "disable_web_page_preview": "true"})
    try:  # keep the finished file privately for publishing after approval (runners are thrown away)
        file_ref = publisher.stash(dst, key)
    except Exception as e:
        file_ref = None
        print(f"Private clip store upload failed ({publisher.scrub(e)[:200]}); publishing will use Telegram's copy")
    s.setdefault("clips", {})[key] = {  # performance ledger: one record per sent clip, filled in as it is published
        "campaign": campaign["name"], "creator": campaign.get("creator") or m["who"],
        "category": m.get("category") or viral.category(campaign.get("category")),
        "source_platform": re.sub(r"^(?:https?://)?(?:www\.)?([^/]+).*", r"\1", m["url"]) if m["url"].startswith("http") else "file",
        "source_url": m["url"], "section": m["section"], "score": m.get("score"), "score_basis": m.get("basis"),
        "confidence": m.get("confidence"), "hook": m.get("hook") or caption.splitlines()[0], "template": layout,
        "sent": time.strftime("%Y-%m-%d"), "status": "pending", "posts": {}, "views": {}, "earnings_usd": None}
    s["pending"][key] = {"source": m["url"], "campaign": campaign["name"], "caption": caption,
                         "checklist": checklist(campaign), "layout": layout, "platforms": allowed, "msg_id": sent.get("message_id"),
                         "tg_file_id": (sent.get("video") or {}).get("file_id"), "file_ref": file_ref,
                         "moment": {k: m.get(k) for k in ("id", "url", "title", "who", "views", "section", "game_id",
                                                          "duration", "created_at", "score", "hook", "reason") if k in m}}


def link_moments(link, campaign):
    """A link pasted into Telegram. Twitch past streams use viewers' clips; anything else the video's own signal."""
    try:
        if (vod := re.search(r"twitch\.tv/videos/(\d+)", link["url"])) and campaign.get("vod_analysis") != "engine":
            found = map(as_moment, vod_clips(vod[1], twitch_headers()))
        else:
            found = video_moments(link["url"], campaign)
        for m in found:
            yield {**m, "layout": link.get("layout")}
    except Exception as e:  # tell the user once, then drop the link
        link["added"] = 0
        why = str(e).replace(TG_TOKEN or "\0", "***")[-300:]
        print(f"Link failed {link['url']}: {why}")
        tg("sendMessage", data={"chat_id": CHAT, "text": f"⚠️ Couldn't clip {link['url']}\n{why}"})


def moments(campaign, links=()):
    for link in links:  # pasted links first: you're waiting on them
        if link["campaign"] == campaign["name"]:
            yield from link_moments(link, campaign)
    if campaign.get("twitch") or campaign.get("twitch_vods"):
        headers = twitch_headers()
        for vod in campaign.get("twitch_vods", []):
            yield from map(as_moment, vod_clips(str(vod), headers))
        for login in campaign.get("twitch", []):
            yield from twitch_moments(login, campaign, headers)
    for channel in campaign.get("youtube", []):
        yield from youtube_moments(channel, campaign)
    for entry in campaign.get("videos", []):
        yield from video_moments(entry, campaign)


SOURCES = ("twitch", "twitch_vods", "youtube", "videos")
CAMPAIGN_KEYS = set(SOURCES) | {
    # engine settings
    "name", "active", "max_per_run", "hours", "min_views", "per_video", "clip_seconds", "layout", "face", "cam",
    "gameplay_only", "min_motion", "language", "tags", "fallback_caption", "mask_swears", "platforms", "rules",
    "min_score", "clip_min_seconds", "clip_max_seconds", "max_clips_per_source", "max_source_minutes", "keywords",
    "vod_analysis", "visibility", "submit", "whop_bounty_id",
    # campaign facts, for comparing campaigns (the engine doesn't use them)
    "id", "url", "creator", "category", "payment", "deadline", "budget_usd", "joined", "notes"}


def check_campaigns(campaigns):
    """Catch config mistakes (typos, no sources, duplicate names) so adding a campaign never needs code changes."""
    problems, names = [], set()
    for c in campaigns:
        name = c.get("name") or "?"
        if name == "?" or name in names:
            problems.append(f"campaign {name!r}: missing or duplicate name")
        names.add(name)
        problems += [f"{name}: unknown setting {k!r} (typo?)" for k in c if k not in CAMPAIGN_KEYS]
        if c.get("active", True) and not any(c.get(k) for k in SOURCES):
            problems.append(f"{name}: no sources ({', '.join(SOURCES)}); only pasted links will be clipped")
        if c.get("layout", "auto") not in ("auto", "split", "full", "fit"):
            problems.append(f"{name}: layout must be auto, split, full or fit")
    return problems


def done_redo(s, m):
    """A redo leaves the queue only once it was made or found unusable; errors keep it for the next run."""
    if m.get("redo"):
        s["redo"] = [r for r in s.get("redo", []) if r["moment"]["id"] != m["id"]]


def tg_file(file_id, dst):
    """Download a file the bot sent earlier (Telegram allows bots up to 20 MB)."""
    path = tg("getFile", data={"file_id": file_id})["file_path"]
    r = requests.get(f"https://api.telegram.org/file/bot{TG_TOKEN}/{path}", timeout=300)
    r.raise_for_status()
    pathlib.Path(dst).write_bytes(r.content)
    return dst


def after_approval(s, campaigns):
    """Steps 12-14: publish approved clips, submit live links to their campaigns, refresh views and earnings.
    Each step is isolated: a broken platform never stops clip-making."""
    print("Publishing connections: " + ", ".join(f"{publisher.NAMES[p]} {v}" for p, v in publisher.health().items()))

    def notify(job, text):
        tg("sendMessage", data={"chat_id": CHAT, "reply_to_message_id": job.get("msg_id"), "allow_sending_without_reply": "true",
                                "disable_web_page_preview": "true", "text": f"[{job['campaign']}] Publishing\n{text}"})
    for step, fn in (("publish", lambda: publisher.run_queue(s, campaigns, notify, tg_file, save_state)),
                     ("submit", lambda: submit.run(s, campaigns, tg, CHAT)),
                     ("stats", lambda: publisher.refresh_stats(s, campaigns)),
                     ("clip store cleanup", lambda: publisher.prune(s)),
                     ("forget old records", lambda: publisher.forget_old(s))):
        try:
            fn()
        except Exception as e:
            print(f"After-approval step {step} failed: {publisher.scrub(e)[:300]}")
        save_state(s)


def main():
    global save_state
    s = load_state()
    campaigns = json.loads((ROOT / "campaigns.json").read_text())
    for problem in check_campaigns(campaigns):
        print(f"Config warning: {problem}")
    if PREVIEW_ONLY:
        save_state = lambda s: None  # noqa: E731 - a preview run leaves state.json untouched
    else:
        handle_telegram(s, campaigns)
        after_approval(s, campaigns)
    made = tries = 0
    failed = s.setdefault("failed", {})
    links = s.setdefault("links", [])
    seen = set(s["seen"])
    if PREVIEW_LINK:  # preview one link under one campaign, even a paused one (onboarding test)
        chosen = [c for c in campaigns if c["name"] == PREVIEW_CAMPAIGN]
        if not chosen:  # never fall back to another campaign: its rules and tags would be applied to this footage
            raise SystemExit(f"Preview campaign {PREVIEW_CAMPAIGN!r} not found in campaigns.json")
        campaigns = [{**chosen[0], "active": True}]
        links = [{"url": PREVIEW_LINK, "campaign": campaigns[0]["name"], "added": time.time()}]
    for campaign in campaigns:
        if campaign.get("active", True) is False:
            print(f"Campaign {campaign['name']}: paused (active: false)")
            continue
        funnel, views, games, listed, made_here = {}, {}, {}, set(), 0
        count = lambda d, k: d.__setitem__(k, d.get(k, 0) + 1)  # noqa: E731
        try:
            matcher_for(campaign)  # a bad reference photo fails the campaign once, not every clip
            redo = [{**r["moment"], "redo": True} for r in s.get("redo", []) if r["campaign"] == campaign["name"]]
            source = itertools.chain(redo, moments(campaign, links))  # owner-requested redos first
            if PREVIEW_CLIP_IDS:  # re-render chosen clips (e.g. ones awaiting approval) to inspect them
                ids = "&".join(f"id={i}" for i in PREVIEW_CLIP_IDS)
                r = requests.get(f"https://api.twitch.tv/helix/clips?{ids}", headers=twitch_headers(), timeout=30)
                r.raise_for_status()
                source = map(as_moment, r.json()["data"])
                seen = set()
            for m in source:
                if m["id"] in listed:
                    count(funnel, "duplicate"); continue
                listed.add(m["id"])
                v = m["views"]
                count(views, "unknown" if v is None else "1000+" if v >= 1000 else "500-999" if v >= 500
                      else "100-499" if v >= 100 else "50-99" if v >= 50 else "<50")
                if m["id"] in seen:
                    done_redo(s, m)
                    count(funnel, "already done"); continue
                if failed.get(m["id"], 0) >= 2:
                    done_redo(s, m)
                    count(funnel, "failed twice"); continue
                if v is not None and v < campaign.get("min_views", 50) and not m.get("redo"):
                    count(funnel, "below min_views"); continue
                count(games, m.get("game_id") or "-")
                if made >= MAX_PER_RUN or made_here >= campaign.get("max_per_run", MAX_PER_RUN) \
                        or tries >= 3 * MAX_PER_RUN:  # stop a broken run from grinding through 400 clips
                    count(funnel, "over run cap"); continue
                tries += 1
                try:
                    make_and_send(m, campaign, s)
                    done_redo(s, m)
                    s["seen"].append(m["id"])  # only successes; a failed clip gets one more try next run
                    made += 1
                    made_here += 1
                    count(funnel, "sent")
                except NotUsable as e:  # won't change on retry: skip for good
                    s["seen"].append(m["id"])
                    done_redo(s, m)
                    count(funnel, "skipped: " + re.sub(r" \(.*", "", str(e)))
                    print(f"Skipped {m['url']}: {e}")
                except Exception as e:  # one bad clip must not stop the run
                    count(funnel, "error")
                    failed[m["id"]] = failed.get(m["id"], 0) + 1
                    print(f"Skipped {m['url']}: {str(e).replace(TG_TOKEN or '\0', '***')}")
                save_state(s)
        except Exception as e:  # one broken source must not stop the other campaigns
            print(f"Campaign {campaign['name']} failed: {str(e).replace(TG_TOKEN or '\0', '***')}")
        fmt = lambda d: ", ".join(f"{k} {n}" for k, n in sorted(d.items(), key=lambda kv: -kv[1]))  # noqa: E731
        print(f"Funnel {campaign['name']}: {len(listed)} listed | {fmt(funnel)}\n"
              f"  views of listed: {fmt(views)}\n  categories of new clips >= min_views: {fmt(games)}")
    for campaign in campaigns:  # per-campaign records, never mixed: every pending/done entry carries its campaign
        name = campaign["name"]
        done = [d for d in s["done"].values() if d.get("campaign") == name]
        print(f"Status {name}: {sum(p.get('campaign') == name for p in s['pending'].values())} awaiting approval, "
              f"{sum(d.get('status') == 'approved' for d in done)} approved, {sum(d.get('status') == 'rejected' for d in done)} rejected")
    s["links"] = [lk for lk in links if time.time() - lk["added"] < LINK_DAYS * 86400]
    save_state(s)
    print(f"Sent {made} new clip(s) for approval.")


if __name__ == "__main__":
    main()
