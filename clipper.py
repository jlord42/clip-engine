"""Clip engine: find the most re-watched moments of your campaign streamers,
make them vertical with burned-in captions, and send them to Telegram for approval.

Run once per scheduled job (Windows Task Scheduler or GitHub Actions). State lives in state.json.
Keys come from environment variables or a local .env file (KEY=value lines).
"""
import hashlib
import json
import os
import pathlib
import re
import subprocess
import datetime as dt

import requests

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


def handle_approvals(s):
    """Read button presses since the last run. Only presses from your own chat count."""
    updates = tg("getUpdates", data={"offset": s["tg_offset"], "timeout": 0,
                                     "allowed_updates": json.dumps(["callback_query"])})
    for u in updates:
        s["tg_offset"] = u["update_id"] + 1
        q = u.get("callback_query")
        if not q or str(q["message"]["chat"]["id"]) != CHAT:
            continue
        action, _, key = q["data"].partition(":")
        item = s["pending"].pop(key, None)
        if item:
            approved = action == "ok"
            s["done"][key] = {**item, "status": "approved" if approved else "rejected"}
            if approved:
                tg("sendMessage", data={"chat_id": CHAT, "reply_to_message_id": q["message"]["message_id"],
                                        "text": f"✅ Ready to post. Caption to copy:\n\n{item['caption']}"})
        save_state(s)  # after each press, so a crash never replays it


# ---------- Twitch ----------

def twitch_headers():
    r = requests.post("https://id.twitch.tv/oauth2/token", timeout=30, data={  # body, not URL: keeps the secret out of error text
        "client_id": os.environ["TWITCH_CLIENT_ID"],
        "client_secret": os.environ["TWITCH_CLIENT_SECRET"],
        "grant_type": "client_credentials"})
    r.raise_for_status()
    return {"Client-Id": os.environ["TWITCH_CLIENT_ID"],
            "Authorization": f"Bearer {r.json()['access_token']}"}


def top_clips(login, hours, headers):
    users = requests.get("https://api.twitch.tv/helix/users", params={"login": login},
                         headers=headers, timeout=30).json().get("data", [])
    if not users:
        print(f"Twitch user not found: {login}")
        return []
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    r = requests.get("https://api.twitch.tv/helix/clips", headers=headers, timeout=30,
                     params={"broadcaster_id": users[0]["id"], "started_at": since, "first": 20})
    r.raise_for_status()
    clips = sorted(r.json()["data"], key=lambda c: -c["view_count"])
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
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    params = {"broadcaster_id": v["user_id"], "first": 100, "started_at": start.strftime(fmt),
              "ended_at": dt.datetime.now(dt.timezone.utc).strftime(fmt)}  # people clip VODs after the stream too
    clips = []
    for _ in range(10):  # up to 1,000 clips, highest views first
        r = requests.get("https://api.twitch.tv/helix/clips", params=params, headers=headers, timeout=30)
        r.raise_for_status()
        page = r.json()
        clips += [c for c in page["data"] if c.get("video_id") == vod_id]
        params["after"] = page.get("pagination", {}).get("cursor")
        if not params["after"]:
            break
    clips.sort(key=lambda c: -c["view_count"])
    print(f"Twitch VOD {vod_id} ({twitch_seconds(v['duration']) // 60} min): {len(clips)} clips, "
          f"top views {clips[0]['view_count'] if clips else 0}")
    return clips


# ---------- Captions + render ----------

_model = None


def transcribe(path):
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
    segments, _ = _model.transcribe(audio, language="en", word_timestamps=True, vad_filter=True)
    return [{"word": w.word, "start": w.start, "end": w.end} for seg in segments for w in seg.words]


def ass_time(t):
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


CAM_H, GAME_H = 760, 1160  # 9:16 split: webcam panel on top, gameplay below (1080 wide)


def build_ass(words, per_line=3):
    """Big bold captions, a few words at a time, just under the webcam panel."""
    out = ["[Script Info]", "ScriptType: v4.00+", "PlayResX: 1080", "PlayResY: 1920", "",
           "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, "
           "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV",
           f"Style: Default,DejaVu Sans,84,&H00FFFFFF,&H00000000,&H80000000,-1,1,7,2,8,60,60,{CAM_H + 30}", "",
           "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for i in range(0, len(words), per_line):
        chunk = words[i:i + per_line]
        text = " ".join(w["word"].strip() for w in chunk).upper()
        text = text.replace("{", "(").replace("}", ")").replace("\\", "")  # ASS control chars
        out.append(f"Dialogue: 0,{ass_time(chunk[0]['start'])},{ass_time(chunk[-1]['end'])},Default,,0,0,0,,{text}")
    return "\n".join(out) + "\n"


class NoWebcam(Exception):
    """Clip has no visible face cam, so it can't be made in the split layout."""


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


def find_cam(src, W, H):
    """Locate the streamer's webcam: detect the face across 8 frames, then frame it at the panel's shape."""
    import cv2
    frames = WORK / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    for f in frames.glob("*.png"):
        f.unlink()
    subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(src), "-vf", "fps=1", "-frames:v", "8",
                    str(frames / "f%02d.png")], check=True)
    det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    per_frame = [[tuple(int(v) for v in b) for b in det.detectMultiScale(
        cv2.cvtColor(cv2.imread(str(f)), cv2.COLOR_BGR2GRAY), 1.1, 6, minSize=(H // 20, H // 20))]
        for f in sorted(frames.glob("*.png"))]
    face = pick_face(per_frame)
    if not face:
        return None
    fx, fy, fw, fh = face
    cw = min(W, fw * 3.6)  # shortcut: fixed head-to-panel ratio; set "cam" in campaigns.json if a layout crops badly
    ch = min(H, cw * CAM_H / 1080)
    cw = ch * 1080 / CAM_H
    x = min(max(0, fx + fw / 2 - cw / 2), W - cw)
    y = min(max(0, fy + fh * 0.6 - ch / 2), H - ch)
    return tuple(int(v) // 2 * 2 for v in (x, y, cw, ch))


def render(src, ass, dst, cam):
    """Split 9:16: webcam box `cam` (x, y, w, h in source pixels) on top, centre of the gameplay below, captions between."""
    x, y, w, h = cam
    graph = (f"[0:v]split[a][b];[a]crop={w}:{h}:{x}:{y},scale=1080:{CAM_H}[cam];"
             f"[b]crop=ih*1080/{GAME_H}:ih,scale=1080:{GAME_H}[game];"
             f"[cam][game]vstack,ass={pathlib.Path(ass).name}[v]")  # bare name + cwd: "C:\\..." paths break ffmpeg filters
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(pathlib.Path(src).resolve()), "-filter_complex", graph,
                    "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
                    "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(pathlib.Path(dst).resolve())],
                   check=True, cwd=pathlib.Path(ass).resolve().parent)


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


# ---------- Pipeline ----------

def as_moment(c):
    return {"id": c["id"], "url": c["url"], "title": c["title"], "who": c["broadcaster_name"],
            "views": c["view_count"], "section": None}


def twitch_moments(login, campaign, headers):
    yield from map(as_moment, top_clips(login, campaign.get("hours", 48), headers))


def download(m, dst):
    cmd = ["yt-dlp", "-q", "--no-warnings", "-f", "bv*[height<=1080]+ba/b", "--merge-output-format", "mp4", "-o", str(dst)]
    if m["section"]:
        a, b = m["section"]
        cmd += ["--download-sections", f"*{a}-{b}", "--force-keyframes-at-cuts"]
    run(cmd + [m["url"]])


def make_and_send(m, campaign, s):
    key = hashlib.md5(m["id"].encode()).hexdigest()[:12]  # Telegram button data is max 64 bytes
    WORK.mkdir(exist_ok=True)
    src, ass, dst = WORK / f"{key}.mp4", WORK / f"{key}.ass", WORK / f"{key}_v.mp4"
    download(m, src)
    W, H = frame_size(src)
    cam = campaign.get("cam")  # optional fixed webcam box as fractions of the frame: [x, y, w, h]
    cam = tuple(int(f * d) // 2 * 2 for f, d in zip(cam, (W, H, W, H))) if cam else find_cam(src, W, H)
    if not cam:
        raise NoWebcam("no webcam face found")
    ass.write_text(build_ass(transcribe(src)))
    render(src, ass, dst, cam)
    caption = f"{m['title']}\n\n{' '.join(campaign.get('tags', []))}".strip()
    buttons = {"inline_keyboard": [[{"text": "✅ Approve", "callback_data": f"ok:{key}"},
                                    {"text": "❌ Reject", "callback_data": f"no:{key}"}]]}
    at = f" · from {m['section'][0] // 60}:{m['section'][0] % 60:02d}" if m["section"] else ""
    info = f"[{campaign['name']}] {m['who']} · {m['views']} views{at}\n{m['url']}\n\n{caption}"
    with open(dst, "rb") as f:
        tg("sendVideo", files={"video": f}, data={
            "chat_id": CHAT, "caption": info[:1024], "supports_streaming": "true",
            "reply_markup": json.dumps(buttons)})
    s["pending"][key] = {"source": m["url"], "campaign": campaign["name"], "caption": caption}


def moments(campaign):
    if campaign.get("twitch") or campaign.get("twitch_vods"):
        headers = twitch_headers()
        for vod in campaign.get("twitch_vods", []):
            yield from map(as_moment, vod_clips(str(vod), headers))
        for login in campaign.get("twitch", []):
            yield from twitch_moments(login, campaign, headers)
    for channel in campaign.get("youtube", []):
        yield from youtube_moments(channel, campaign)


def main():
    s = load_state()
    handle_approvals(s)
    made = tries = 0
    failed = s.setdefault("failed", {})
    for campaign in json.loads((ROOT / "campaigns.json").read_text()):
        try:
            for m in moments(campaign):
                if made >= MAX_PER_RUN or tries >= 3 * MAX_PER_RUN:  # stop a broken run from grinding through 400 clips
                    break
                if m["id"] in s["seen"] or failed.get(m["id"], 0) >= 2 or m["views"] < campaign.get("min_views", 50):
                    continue
                tries += 1
                try:
                    make_and_send(m, campaign, s)
                    s["seen"].append(m["id"])  # only successes; a failed clip gets one more try next run
                    made += 1
                except NoWebcam:  # won't change on retry: skip for good
                    s["seen"].append(m["id"])
                    print(f"Skipped {m['url']}: no webcam in shot")
                except Exception as e:  # one bad clip must not stop the run
                    failed[m["id"]] = failed.get(m["id"], 0) + 1
                    print(f"Skipped {m['url']}: {str(e).replace(TG_TOKEN or '\0', '***')}")
                save_state(s)
        except Exception as e:  # one broken source must not stop the other campaigns
            print(f"Campaign {campaign['name']} failed: {str(e).replace(TG_TOKEN or '\0', '***')}")
    print(f"Sent {made} new clip(s) for approval.")


if __name__ == "__main__":
    main()
