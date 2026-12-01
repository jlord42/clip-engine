"""Clip engine: find the most-watched Twitch clips of your campaign streamers,
make them vertical with burned-in captions, and send them to Telegram for approval.

Run once per scheduled job (see .github/workflows/clip.yml). State lives in state.json.
"""
import hashlib
import json
import os
import pathlib
import subprocess
import datetime as dt

import requests

ROOT = pathlib.Path(__file__).parent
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
    return sorted(r.json()["data"], key=lambda c: -c["view_count"])


# ---------- Captions + render ----------

_model = None


def transcribe(path):
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        _model = WhisperModel(os.environ.get("WHISPER_MODEL", "base"), device="cpu", compute_type="int8")
    segments, _ = _model.transcribe(str(path), word_timestamps=True, vad_filter=True)
    return [{"word": w.word, "start": w.start, "end": w.end} for seg in segments for w in seg.words]


def ass_time(t):
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def build_ass(words, per_line=3):
    """Big bold captions, a few words at a time, in the lower middle of a 1080x1920 frame."""
    out = ["[Script Info]", "ScriptType: v4.00+", "PlayResX: 1080", "PlayResY: 1920", "",
           "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, "
           "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV",
           "Style: Default,DejaVu Sans,84,&H00FFFFFF,&H00000000,&H80000000,-1,1,6,2,2,60,60,520", "",
           "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for i in range(0, len(words), per_line):
        chunk = words[i:i + per_line]
        text = " ".join(w["word"].strip() for w in chunk).upper()
        text = text.replace("{", "(").replace("}", ")").replace("\\", "")  # ASS control chars
        out.append(f"Dialogue: 0,{ass_time(chunk[0]['start'])},{ass_time(chunk[-1]['end'])},Default,,0,0,0,,{text}")
    return "\n".join(out) + "\n"


def render(src, ass, dst):
    """Landscape -> 9:16: blurred full-screen copy behind the original, captions on top."""
    graph = ("[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=20:5[bg];"
             "[0:v]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,"
             f"ass={ass}[v]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-filter_complex", graph,
                    "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
                    "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(dst)], check=True)


# ---------- Pipeline ----------

def make_and_send(clip, campaign, s):
    key = hashlib.md5(clip["id"].encode()).hexdigest()[:12]  # Telegram button data is max 64 bytes
    WORK.mkdir(exist_ok=True)
    src, ass, dst = WORK / f"{key}.mp4", WORK / f"{key}.ass", WORK / f"{key}_v.mp4"
    subprocess.run(["yt-dlp", "-q", "-o", str(src), clip["url"]], check=True)
    ass.write_text(build_ass(transcribe(src)))
    render(src, ass, dst)
    caption = f"{clip['title']}\n\n{' '.join(campaign.get('tags', []))}".strip()
    buttons = {"inline_keyboard": [[{"text": "✅ Approve", "callback_data": f"ok:{key}"},
                                    {"text": "❌ Reject", "callback_data": f"no:{key}"}]]}
    info = (f"[{campaign['name']}] {clip['broadcaster_name']} · {clip['view_count']} views\n\n{caption}")
    with open(dst, "rb") as f:
        tg("sendVideo", files={"video": f}, data={
            "chat_id": CHAT, "caption": info[:1024], "supports_streaming": "true",
            "reply_markup": json.dumps(buttons)})
    s["pending"][key] = {"source": clip["url"], "campaign": campaign["name"], "caption": caption}


def main():
    s = load_state()
    handle_approvals(s)
    headers = twitch_headers()
    made = 0
    for campaign in json.loads((ROOT / "campaigns.json").read_text()):
        for login in campaign.get("twitch", []):
            for clip in top_clips(login, campaign.get("hours", 48), headers):
                if made >= MAX_PER_RUN:
                    break
                if clip["id"] in s["seen"] or clip["view_count"] < campaign.get("min_views", 50):
                    continue
                s["seen"].append(clip["id"])
                try:
                    make_and_send(clip, campaign, s)
                    made += 1
                except Exception as e:  # one bad clip must not stop the run
                    print(f"Skipped {clip['url']}: {str(e).replace(TG_TOKEN or '\0', '***')}")
                save_state(s)
    print(f"Sent {made} new clip(s) for approval.")


if __name__ == "__main__":
    main()
