"""Run: python test_clipper.py  (needs ffmpeg; no network)."""
import pathlib
import subprocess
import tempfile

from clipper import ROOT, check_output, hook_line, looks_like_stream_title, transcribe, checklist, download, loudness_heatmap, video_moments, ass_time, build_ass, peak_windows, pick_face, render, twitch_seconds

assert ass_time(0) == "0:00:00.00"
assert ass_time(65.5) == "0:01:05.50"
assert ass_time(3725.25) == "1:02:05.25"

words = [{"word": w, "start": i * 0.5, "end": i * 0.5 + 0.4} for i, w in enumerate(" no {way} he did that".split())]
ass = build_ass(words)
lines = [l for l in ass.splitlines() if l.startswith("Dialogue")]
assert len(lines) == 5, lines  # one event per spoken word, 3-word lines
assert "(WAY) HE" in lines[0] and r"{\c&H0000E5FF&}NO" in lines[0], lines[0]  # first word highlighted
assert r"\t(0,90" in lines[0] and r"\t(0,90" not in lines[1]  # pop only when a new line appears
assert lines[0].split(",")[1:3] == ["0:00:00.00", "0:00:00.50"]  # until the next word starts
assert lines[2].split(",")[1:3] == ["0:00:01.00", "0:00:01.40"]  # last word of the line: its own end

with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d)
    src, sub, dst = d / "in.mp4", d / "c.ass", d / "out.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=1280x720:duration=3",
                    "-f", "lavfi", "-i", "sine=duration=3", "-shortest", str(src)], check=True)
    sub.write_text(ass)
    render(src, sub, dst, (0, 0, 640, 450))
    lufs = subprocess.run(["ffmpeg", "-nostats", "-i", str(dst), "-af", "ebur128", "-f", "null", "-"],
                          capture_output=True, text=True).stderr.rsplit("I:", 1)[1].split("LUFS")[0]
    assert -16 <= float(lufs) <= -12, lufs  # BUGS #10: normalised towards -14 LUFS
    mute = d / "mute.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=1280x720:duration=2", str(mute)], check=True)
    render(mute, sub, d / "mute_out.mp4", (0, 0, 640, 450))  # no audio track must not break loudnorm
    size = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height",
                           "-of", "csv=p=0", str(dst)], capture_output=True, text=True, check=True).stdout.strip()
    assert size == "1080,1920", size
    check_output(dst)  # 1080x1920, square pixels (phones show it undistorted)
    sar = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=sample_aspect_ratio", "-select_streams", "v",
                          "-of", "csv=p=0", str(dst)], capture_output=True, text=True).stdout.strip()
    assert sar == "1:1", sar

hm = [{"start_time": i * 10, "end_time": i * 10 + 10, "value": v} for i, v in enumerate([0.1, 0.9, 0.85, 0.2, 0.3, 1.0, 0.1])]
w = peak_windows(hm, n=3, length=30)
assert w[0] == (40, 70), w            # top peak (50-60s) centred in a 30s window
assert all(abs(a - b) >= 30 for (a, _), (b, _) in zip(w, w[1:])), w  # no overlaps
assert peak_windows([], 3, 30) == []

assert twitch_seconds("3h2m1s") == 10921 and twitch_seconds("45s") == 45

# A webcam face stays put across frames; a one-off face in gameplay is ignored.
cam = (100, 50, 80, 80)
frames = [[cam, (900, 600, 60, 60)], [(102, 51, 80, 80)], [(99, 49, 82, 82)], [], [(101, 50, 80, 80)]]
assert all(abs(a - b) <= 2 for a, b in zip(pick_face(frames), cam)), pick_face(frames)
assert pick_face([[cam], [], []]) is None

# Local file: the loud burst at 60-65s is picked, and the section is cut out of the file.
inbox = ROOT / "inbox"
inbox.mkdir(exist_ok=True)
vid = inbox / "_test_loud.mp4"
try:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=320x180:duration=90",
                    "-f", "lavfi", "-i", "sine=f=300:duration=90", "-af", "volume='if(between(t,60,65),1,0.02)':eval=frame",
                    "-shortest", str(vid)], check=True)
    heat = loudness_heatmap(vid)
    assert 88 <= len(heat) <= 91, len(heat)
    ms = list(video_moments("inbox/_test_loud.mp4", {"per_video": 1, "clip_seconds": 30}))
    a, b = ms[0]["section"]
    assert a <= 60 and b >= 65, ms[0]["section"]  # the burst is inside the clip
    with tempfile.TemporaryDirectory() as d:
        out = pathlib.Path(d) / "cut.mp4"
        download(ms[0], out)
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)],
                                   capture_output=True, text=True).stdout)
        assert 28 <= dur <= 32, dur
finally:
    vid.unlink(missing_ok=True)

assert checklist({"platforms": ["TikTok", "X"], "rules": ["Caption mentions JasonTheWeen"]}) == \
    "Post on: TikTok, X\n• Caption mentions JasonTheWeen"
assert checklist({}) == ""

import scout  # noqa: E402
page = ("[ Reach·2w JasonTheWeen Pool $2.7K/$12.4K54$2/1K](https://contentrewards.com/c/campaigns/a1)"
        "[ Reach·2w JasonTheWeen Pool $2.7K/$12.4K54$2/1K](https://contentrewards.com/c/campaigns/a1)"
        "[ Rivet·1mo Rivet Live $60/$1K3$3/1K](https://contentrewards.com/c/campaigns/b2)")
cs = scout.campaigns(page)
assert [c["url"][-2:] for c in cs] == ["b2", "a1"], cs  # deduped; $940 for 4 beats $9.7K for 55
assert cs[1]["left"] == 9700 and cs[1]["clippers"] == 54 and cs[1]["rate"] == "$2"

# Telegram: paste a link -> pick a campaign -> queued; approve still works; other chats are ignored.
import clipper  # noqa: E402
sent = []
clipper.CHAT = "42"
clipper.save_state = lambda st: None
camps = [{"name": "TJR"}, {"name": "JasonTheWeen"}]
st = {"tg_offset": 0, "pending": {"k1": {"caption": "cap", "checklist": "Post on: TikTok"}}, "done": {}}
updates = [
    {"update_id": 1, "message": {"chat": {"id": 42}, "message_id": 7, "text": "clip this https://youtu.be/abc pls"}},
    {"update_id": 0, "message": {"chat": {"id": 42}, "message_id": 6, "text": "https://youtu.be/vlog full"}},
    {"update_id": 2, "message": {"chat": {"id": 666}, "message_id": 8, "text": "https://evil.example/x"}},
]
clipper.tg = lambda method, **kw: sent.append((method, kw.get("data", {}))) or (updates if method == "getUpdates" else {})
clipper.handle_telegram(st, camps)
assert list(st["asks"].values()) == [{"url": "https://youtu.be/abc", "layout": None},  # stranger's link ignored,
                                     {"url": "https://youtu.be/vlog", "layout": "full"}], st["asks"]  # word picks template
lk = next(iter(st["asks"]))
updates = [
    {"update_id": 3, "callback_query": {"data": f"c:{lk}:1", "message": {"chat": {"id": 42}, "message_id": 9}}},
    {"update_id": 4, "callback_query": {"data": "ok:k1", "message": {"chat": {"id": 42}, "message_id": 10}}},
]
clipper.handle_telegram(st, camps)
assert st["links"][0]["url"] == "https://youtu.be/abc" and st["links"][0]["campaign"] == "JasonTheWeen"
assert st["done"]["k1"]["status"] == "approved" and st["tg_offset"] == 5
assert any("Post on: TikTok" in d.get("text", "") for _, d in sent)

# A link that can't be read: you get told once and it's dropped.
clipper.video_moments = lambda url, c: (_ for _ in ()).throw(RuntimeError("Sign in to confirm you're not a bot"))
link = {"url": "https://youtu.be/abc", "campaign": "JasonTheWeen", "added": 1e12}
assert list(clipper.moments({"name": "JasonTheWeen"}, [link])) == [] and link["added"] == 0
assert "Couldn't clip" in sent[-1][1]["text"]

# Twitch: follows the page cursor (BUGS #1: only the first 20 clips were ever seen) and sorts by views.
class FakeResp:
    def __init__(self, data): self.data = data
    def raise_for_status(self): pass
    def json(self): return self.data
calls = []
def fake_get(url, params=None, **kw):
    calls.append(dict(params or {}))
    if url.endswith("/users"):
        return FakeResp({"data": [{"id": "99"}]})
    page = {None: (["a", "b"], "c1"), "c1": (["c", "d"], "c2"), "c2": (["e"], None)}[params.get("after")]
    clips = [{"id": i, "view_count": ord(i), "video_id": "v1" if i in "ace" else "v2"} for i in page[0]]
    return FakeResp({"data": clips, "pagination": {"cursor": page[1]} if page[1] else {}})
real_get = clipper.requests.get
clipper.requests.get = fake_get
try:
    got = clipper.top_clips("jason", 24, {})
    assert [c["id"] for c in got] == ["e", "d", "c", "b", "a"], got  # all 3 pages, most viewed first
    assert all(c.get("first") == 100 for c in calls[1:]) and "ended_at" in calls[1], calls
    assert [c["id"] for c in clipper.clip_pages({}, {}, keep=lambda c: c["video_id"] == "v1")] == ["e", "c", "a"]
    assert len(clipper.clip_pages({}, {}, pages=1)) == 2  # page cap respected
finally:
    clipper.requests.get = real_get

# A button on a clip that was cleared in a redo gets a reply instead of silence; a repeat press of a done clip doesn't.
sent.clear()
st = {"tg_offset": 0, "pending": {}, "done": {"d1": {"status": "approved"}}}
updates = [{"update_id": 1, "callback_query": {"id": "q", "data": "ok:gone", "message": {"chat": {"id": 42}, "message_id": 3}}},
           {"update_id": 2, "callback_query": {"id": "q", "data": "ok:d1", "message": {"chat": {"id": 42}, "message_id": 4}}}]
clipper.tg = lambda method, **kw: sent.append((method, kw.get("data", {}))) or (updates if method == "getUpdates" else {})
clipper.handle_telegram(st, camps)
texts = [d.get("text", "") for m, d in sent if m == "sendMessage"]
assert len(texts) == 1 and "replaced in a redo" in texts[0], texts
assert sum(m == "answerCallbackQuery" for m, _ in sent) == 2

# Run funnel: every listed clip is counted under exactly one reason.
import io, contextlib, json as _json  # noqa: E402
_real_loads = _json.loads
ms = [{"id": i, "url": i, "views": v, "game_id": g} for i, v, g in
      [("a", 5000, "1"), ("a", 5000, "1"), ("b", 40, "1"), ("c", 900, "509658"), ("d", 300, "2"), ("old", 999, "1")]]
def fake_send(m, c, st):
    if m["game_id"] == "509658":
        raise clipper.NotUsable("Just Chatting, not gameplay")
clipper.moments, clipper.make_and_send, clipper.matcher_for = (lambda c, links: iter(ms)), fake_send, (lambda c: None)
clipper.load_state = lambda: {"seen": ["old"], "pending": {}, "done": {}, "tg_offset": 0}
clipper.json.loads = lambda txt, _l=_real_loads: [{"name": "J", "min_views": 100}] if txt.lstrip().startswith("[") else _l(txt)
clipper.PREVIEW_ONLY = True
out = io.StringIO()
with contextlib.redirect_stdout(out):
    clipper.main()
line = out.getvalue()
assert "5 listed" in line and "duplicate 1" in line and "already done 1" in line and "below min_views 1" in line, line
assert "sent 2" in line and "skipped: Just Chatting, not gameplay 1" in line and "Sent 2 new" in line, line

# Multi-campaign: per-campaign cap, paused campaigns, config check.
clipper.json.loads = lambda txt, _l=_real_loads: ([{"name": "A", "min_views": 100, "max_per_run": 1, "twitch": ["a"]},
                                                  {"name": "B", "active": False, "twitch": ["b"]},
                                                  {"name": "C", "min_views": 100, "twitch": ["c"]}]
                                                 if txt.lstrip().startswith("[") else _l(txt))
out = io.StringIO()
with contextlib.redirect_stdout(out):
    clipper.main()
log = out.getvalue()
funnel_a = next(l for l in log.splitlines() if l.startswith("Funnel A"))
assert "sent 1," in funnel_a and "over run cap 2" in funnel_a, funnel_a  # A capped at 1 clip
assert "sent 2" in next(l for l in log.splitlines() if l.startswith("Funnel C")), log  # C still gets its share
assert "Campaign B: paused" in log and "Funnel B" not in log and "Funnel C" in log, log
assert clipper.check_campaigns([{"name": "X", "twitch": ["x"], "min_veiws": 5}]) == ["X: unknown setting 'min_veiws' (typo?)"]
_json.loads = _real_loads  # undo the patch (clipper.json is the shared json module)
assert clipper.check_campaigns(_json.load(open(ROOT / "campaigns.json"))) == []  # the real config is clean

# Post captions (BUGS #9): stream-style titles are replaced by the best spoken line.
W = lambda t: [{"word": w, "start": i, "end": i + 1} for i, w in enumerate(t.split())]  # noqa: E731
assert hook_line(W("um so yeah. Take some accountability for your actions! okay")) == "Take some accountability for your actions!"
assert hook_line(W("I'm hearing music. It sounds like a party over there")) == "It sounds like a party over there"
assert looks_like_stream_title("🔴HELLO🔴SICK AF🔴NEW FORTNITE") and looks_like_stream_title("wow")
assert hook_line(W("It's fucking crazy bro. We're gonna get bots")) == "We're gonna get bots"  # swearing skipped
assert hook_line(W("Fucking hell. Shit man")) == ""  # nothing clean: caller uses the campaign's fallback caption
assert hook_line(W("It's fucking crazy bro. No way he hit that shot!")) == "No way he hit that shot!"
assert not looks_like_stream_title("PROD ASKING OTHERS TO TAKE ACCOUNTABILITY.")

# Transcription crash (BUGS #3): retried without VAD, then captions are dropped instead of losing the clip.
class Seg:
    def __init__(self): self.words = [type("W", (), {"word": " hi", "start": 0.0, "end": 0.5})()]
class FlakyModel:
    def __init__(self, fail_times): self.n = fail_times
    def transcribe(self, audio, **kw):
        def gen():
            if self.n > 0:
                self.n -= 1
                raise IndexError("boolean index did not match indexed array")
            yield Seg()
        return gen(), None
with tempfile.TemporaryDirectory() as d:
    a = pathlib.Path(d) / "a.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=duration=1", str(a)], check=True)
    clipper._model = FlakyModel(1)
    assert transcribe(a) == [{"word": " hi", "start": 0.0, "end": 0.5}]
    clipper._model = FlakyModel(2)
    try:  # audible audio but no words: retried later, never sent captionless
        transcribe(a)
        raise AssertionError("captionless clip not stopped")
    except RuntimeError as e:
        assert "will retry" in str(e), e
    class GapModel:  # VAD pass finds only a word at the end; the no-VAD pass finds the whole clip
        def transcribe(self, audio, vad_filter=True, **kw):
            ws = [(0.9, 1.0)] if vad_filter else [(0.0, 0.3), (0.4, 0.7), (0.8, 1.0)]
            seg = type("S", (), {"words": [type("W", (), {"word": " w", "start": a, "end": b})() for a, b in ws]})()
            return iter([seg]), None
    clipper._model = GapModel()
    assert len(transcribe(a)) == 3  # low-coverage VAD result replaced
    clipper._model = None

# Webcam box (BUGS #2): a 16:9 webcam with a game-interface line under it -> the box stops at the webcam.
import numpy as np  # noqa: E402
rng = np.random.default_rng(1)
cam_img = (rng.random((270, 480)) * 60 + 100).astype(np.uint8)  # still "room"
frames = []
for _ in range(8):
    g = (rng.random((1080, 1920)) * 255).astype(np.uint8)  # moving gameplay
    g[600, 1300:1900] = 255  # still HUD line below the webcam
    g[300:570, 1400:1880] = cam_img
    g[298:572, 1398], g[298:572, 1881], g[298, 1398:1882], g[571, 1398:1882] = 255, 255, 255, 255  # webcam frame
    frames.append(g)
x, y, w, h = clipper.webcam_rect(frames, (1600, 380, 80, 100), 1920, 1080)
assert abs(x - 1401) <= 8 and abs(y - 301) <= 8 and abs(x + w - 1878) <= 8 and abs(y + h - 568) <= 8, (x, y, w, h)

# Aspect checks: nothing squashed/stretched more than 2%.
clipper.check_stretch("ok", 1600, 900, 984, 553)  # 16:9 into 16:9
try:
    clipper.check_stretch("card", 480, 384, 984, 420)  # 5:4 forced into 2.34:1 -> stretched
    raise AssertionError("distortion not caught")
except ValueError as e:
    assert "stretched" in str(e), e

# On-screen swearing is masked by default (campaign setting mask_swears).
assert clipper.censor("FUCKING,") == "F******," and clipper.censor("SHIT") == "S***" and clipper.censor("NICE") == "NICE"
sw = [{"word": w, "start": i, "end": i + 1} for i, w in enumerate("take some fucking accountability".split())]
assert "F******" in build_ass(sw) and "FUCKING" in build_ass(sw, mask_swears=False)

# Two campaigns in one run stay separate: template, captions/hashtags, checklist, records.
import importlib  # noqa: E402
eng = importlib.reload(clipper)  # fresh module: earlier tests patched functions
two = [{"name": "JasonTheWeen", "twitch": ["jasontheween"], "layout": "split", "tags": ["JasonTheWeen", "#JasonTheWeen"],
        "platforms": ["TikTok", "X"], "rules": ["Jason rule"], "min_views": 100},
       {"name": "TJR", "videos": ["https://drive.example/tjr.mp4"], "layout": "full", "tags": ["#TJR"],
        "platforms": ["TikTok", "Instagram Reels", "YouTube Shorts"], "rules": ["Not on X"]}]
fake_moments = {"JasonTheWeen": [{"id": "jclip", "url": "https://twitch.tv/j/clip/jclip", "title": "jason clip title",
                                  "who": "jasontheween", "views": 900, "section": None, "game_id": "516575"}],
                "TJR": [{"id": "url:tjr@60", "url": "https://drive.example/tjr.mp4", "title": "tjr video title",
                         "who": "TJR", "views": None, "section": (60, 105)}]}
rendered, sent2 = {}, []
eng.moments = lambda c, links: iter(fake_moments[c["name"]])
eng.matcher_for = lambda c: None
eng.download = lambda m, dst: pathlib.Path(dst).write_bytes(b"x")
eng.frame_size = lambda src: (1920, 1080)
eng.analyse = lambda src, W, H, matcher, preview: ((1400, 700, 480, 270), 40.0, 960)
eng.transcribe = lambda path, language="en": [{"word": "hello", "start": 0, "end": 1}]
def fake_render(kind):
    def go(src, ass, dst, *a):
        pathlib.Path(dst).write_bytes(b"x")
        rendered[pathlib.Path(dst).name] = kind
    return go
eng.render, eng.render_full = fake_render("split"), fake_render("full")
eng.check_output = lambda path: None
eng.handle_telegram = lambda st, c: None
eng.tg = lambda method, **kw: sent2.append(kw.get("data", {})) or {}
eng.save_state = lambda st: None
saved = {"seen": [], "pending": {}, "done": {}, "tg_offset": 0}
eng.load_state = lambda: saved
real_loads = eng.json.loads
eng.json.loads = lambda txt: two if txt.lstrip().startswith("[") else real_loads(txt)
eng.PREVIEW_ONLY = False
try:
    with contextlib.redirect_stdout(io.StringIO()) as out2:
        eng.main()
finally:
    eng.json.loads = real_loads
by_campaign = {p["campaign"]: p for p in saved["pending"].values()}
assert set(by_campaign) == {"JasonTheWeen", "TJR"}, saved["pending"]
j, tj = by_campaign["JasonTheWeen"], by_campaign["TJR"]
assert "#JasonTheWeen" in j["caption"] and "#TJR" not in j["caption"] and "X" in j["checklist"], j
assert "#TJR" in tj["caption"] and "Jason" not in tj["caption"] and "Not on X" in tj["checklist"], tj
assert "X" not in tj["checklist"].split("\n")[0], tj  # TJR posting list has no X
assert sorted(rendered.values()) == ["full", "split"], rendered  # each campaign used its own template
# Every clip shows exactly where Approve will publish it; the approval only covers those platforms.
assert j["platforms"] == ["tiktok", "x"] and tj["platforms"] == ["tiktok", "instagram", "youtube"], (j, tj)
shown = [d.get("caption", "") for d in sent2 if "Approve = publish to" in d.get("caption", "")]
assert len(shown) == 2 and any("X: no" in c and "Instagram: yes" in c for c in shown), shown
assert any("X: yes" in c and "YouTube Shorts: no" in c and "Jason rule" in c for c in shown), shown
assert "Status JasonTheWeen: 1 awaiting approval" in out2.getvalue() and "Status TJR: 1 awaiting approval" in out2.getvalue()

# Viral engine wired in: a long source yields distinct, scored, sentence-aligned sections.
from test_viral import talk  # noqa: E402
story = ["Nobody believes me but I lost a million dollars in one trade!",
         "I was up all night watching the chart drop every single minute.",
         "My wife walked in and asked why I was crying at five in the morning.",
         "And that is the day I learned to always use a stop loss!"]
filler = ["and then we kind of went over there and looked at the stuff for a while."] * 6
src_words = talk(*filler, *story, *filler, *story, *filler)
eng2 = importlib.reload(clipper)
eng2.transcribe = lambda path, language="en": src_words
eng2.loudness_heatmap = lambda path: [{"start_time": i, "end_time": i + 1, "value": -20.0} for i in range(int(src_words[-1]["end"]) + 1)]
got = list(eng2.ranked_moments("x.m4a", {"max_clips_per_source": 3, "clip_min_seconds": 12, "clip_max_seconds": 45}))
assert len(got) >= 2 and all("score" in g and g["section"][1] > g["section"][0] for g in got), got
assert got[0]["hook"].startswith("Nobody believes me"), got[0]
fallback = list(eng2.ranked_moments("x.m4a", {"min_score": 101, "per_video": 2}))
assert fallback and all(f["reason"].startswith("loudness peak") and "score" not in f for f in fallback), fallback

# HLS sections are fetched segment by segment (no ffmpeg network access) and cut to the exact window.
with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=320x180:duration=30:rate=25",
                    "-f", "lavfi", "-i", "sine=duration=30", "-shortest", "-c:v", "libx264", "-g", "50", "-c:a", "aac",
                    "-f", "hls", "-hls_time", "4", "-hls_list_size", "0", str(d / "v.m3u8")], check=True)
    files = {f"https://cdn.example/{f.name}": f.read_bytes() for f in d.iterdir()}
    class R:
        def __init__(self, b): self.content, self.text = b, b.decode("latin-1")
        def raise_for_status(self): pass
    eng3 = importlib.reload(clipper)
    eng3.public_get = lambda url, *a, **kw: files[url]
    try:
        segs, init = eng3.hls_segments("https://cdn.example/v.m3u8")
        assert init is None and abs(sum(sg[2] for sg in segs) - 30) < 1, segs
        eng3.hls_section("https://cdn.example/v.m3u8", 10, 22, d / "cut.mp4")
    finally:
        pass
    got = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                str(d / "cut.mp4")], capture_output=True, text=True).stdout)
    assert 11 <= got <= 13, got

# Playlist/segment fetches refuse non-web schemes and private addresses (SSRF guard).
eng4 = importlib.reload(clipper)
for bad in ("file:///etc/passwd", "http://127.0.0.1/x.ts", "http://169.254.169.254/latest", "http://10.0.0.5/a"):
    try:
        eng4.public_get(bad)
        raise AssertionError(f"not refused: {bad}")
    except ValueError:
        pass

# fit template: whole 16:9 frame over blur, phone-shaped, nothing stretched.
eng5 = importlib.reload(clipper)
with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=1920x1080:duration=2",
                    "-f", "lavfi", "-i", "sine=duration=2", "-shortest", str(d / "desk.mp4")], check=True)
    (d / "c.ass").write_text(build_ass([{"word": "chart", "start": 0, "end": 1}], 1400))
    eng5.render_fit(d / "desk.mp4", d / "c.ass", d / "fit.mp4", 1920, 1080)
    eng5.check_output(d / "fit.mp4")

# Visual intelligence: ffmpeg scene detection finds hard cuts (synthetic video: 3 different shots).
with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d)
    for i, src in enumerate(["testsrc", "smptebars", "rgbtestsrc"]):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"{src}=size=320x180:duration=3:rate=25",
                        "-pix_fmt", "yuv420p", str(d / f"s{i}.mp4")], check=True)
    (d / "list.txt").write_text("".join(f"file 's{i}.mp4'\n" for i in range(3)))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(d / "list.txt"),
                    "-c", "copy", str(d / "cuts.mp4")], check=True)
    cuts = importlib.reload(clipper).scene_changes(d / "cuts.mp4")
    assert any(2.5 <= c <= 3.5 for c in cuts) and any(5.5 <= c <= 6.5 for c in cuts), cuts

# Performance ledger: every sent clip gets a record; approval updates it; campaigns never mix.
assert saved["clips"] and {c["campaign"] for c in saved["clips"].values()} == {"JasonTheWeen", "TJR"}, saved.get("clips")
rec = next(c for c in saved["clips"].values() if c["campaign"] == "TJR")
assert rec["template"] == "full" and rec["status"] == "pending" and rec["posts"] == {} and rec["earnings_usd"] is None
assert rec["source_platform"] == "drive.example" and rec["category"] == "general"
key_j = next(k for k, c in saved["clips"].items() if c["campaign"] == "JasonTheWeen")
eng6 = importlib.reload(clipper)
eng6.CHAT, eng6.save_state = "42", (lambda st: None)
eng6.tg = lambda method, **kw: ([{"update_id": 9, "callback_query": {"id": "q", "data": f"ok:{key_j}",
                                  "message": {"chat": {"id": 42}, "message_id": 1}}}] if method == "getUpdates" else {})
eng6.handle_telegram(saved, two)
assert saved["clips"][key_j]["status"] == "approved"

# Category picks the default template when a campaign doesn't set one.
assert clipper.viral.CATEGORIES[clipper.viral.category("Podcast")]["layout"] == "full"

print("all tests passed")
