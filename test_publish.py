"""Run: python test_publish.py  (publishing, submission and Telegram controls; no network, no ffmpeg)."""
import os
import pathlib
import tempfile

import time
import publisher
publisher._orig_backend_for = publisher.backend_for

os.environ["PUBLISH_MODE"] = "live"  # most tests exercise live behaviour; test mode is checked explicitly below
_now = lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())  # noqa: E731
import submit

# Captions: required tags survive, platform limits hold.
long = "This is a very long hook line that goes on and on " * 8
x = publisher.post_text("x", long, ["JasonTheWeen", "#JasonTheWeen"])
assert len(x) <= 280 and x.endswith("JasonTheWeen #JasonTheWeen"), x
assert publisher.post_text("youtube", "Hi", ["#TJR"]).endswith("#TJR #Shorts")
t = publisher.youtube_title(long, ["#TJR"])
assert len(t) <= 100 and t.endswith("#TJR #Shorts"), t
assert len(publisher.post_text("tiktok", long * 10, ["#a"])) <= 2200

# OAuth 1.0a: X's documented example request signs to the documented signature.
h = publisher.oauth1_header("POST", "https://api.twitter.com/1.1/statuses/update.json?include_entities=true",
                            "xvz1evFS4wEEPTGEFPHBog", "kAcSOqF21Fu85e7zjz7ZN2U4ZRhfV3WpwPAoE3Z7kBw",
                            "370773112-GmHxMAgYyLbNEtIKZeRNFsMKPR9EyMZeS9weJAEb", "LswwdoUaIvS8ltyTt5jkRh4J50vUPVVHtR2YPi5kE",
                            params={"status": "Hello Ladies + Gentlemen, a signed OAuth request!"},
                            nonce="kYjzVBB8Y0ZFabxSWbWovY3uYSQ2pTgmZeNu2VS4cg", ts=1318622958)
assert 'oauth_signature="hCtSmYh%2BiHYCEqBWrE7C7hYmtUk%3D"' in h, h

# Secrets never leak into logs or Telegram.
os.environ["X_API_SECRET"] = "supersecretvalue123"
assert "supersecretvalue123" not in publisher.scrub("error with supersecretvalue123 inside")

# Nothing configured: every platform reports "not connected".
for k in list(os.environ):
    if k.startswith(("POSTIZ", "YOUTUBE", "IG_", "X_", "TIKTOK", "WHOP", "GITHUB_TOKEN")):
        del os.environ[k]
assert set(publisher.health().values()) == {"not connected"}
os.environ["X_API_SECRET"] = "supersecretvalue123"  # one secret set alone: X still not connected, but scrubbed
assert publisher.health()["x"] == "not connected"

# Publish queue: posts once per platform, retries, gives up after 3, reports not-connected platforms.
class Fake(publisher.Backend):
    name = "fake"
    def __init__(self, fail=0): self.fail, self.calls = fail, []
    def publish(self, platform, video, text, meta):
        self.calls.append((platform, text, meta["title"]))
        if self.fail:
            self.fail -= 1
            raise RuntimeError("boom token=supersecretvalue123")
        return {"id": f"id-{platform}", "url": f"https://{platform}.example/p", "status": "posted"}
    def stats(self, platform, post): return {"views": 20000}

yt, xb = Fake(), Fake(fail=5)
publisher.backend_for = lambda p: {"youtube": yt, "x": xb}.get(p)
publisher.by_name = lambda n: yt if n == "fake" else None
with tempfile.TemporaryDirectory() as d:
    clip = pathlib.Path(d) / "c.mp4"
    clip.write_bytes(b"v")
    camp = [{"name": "C", "platforms": ["YouTube Shorts", "X", "TikTok"], "tags": ["#C"],
             "payment": {"type": "cpm", "usd_per_1k": 1.0, "min_views_per_video": 10000, "max_payout_per_clip_usd": 500}}]
    s = {"publish": {"k": {"campaign": "C", "caption": "Big moment\n\n#C", "msg_id": 5, "file_ref": "supabase:clips/k.mp4"}}, "clips": {"k": {"campaign": "C"}}}
    publisher.fetch = lambda item, dst, tg_file=None: clip
    notes = []
    for _ in range(4):
        publisher.run_queue(s, camp, lambda job, text: notes.append(text))
    posts = s["publish"]["k"]["posts"]
    assert len(yt.calls) == 1 and yt.calls[0][1] == "Big moment\n\n#C #Shorts" and "#Shorts" in yt.calls[0][2]
    assert posts["youtube"]["status"] == "posted" and posts["youtube"]["url"] == "https://youtube.example/p"
    assert posts["x"]["status"] == "gave_up" and len(xb.calls) == 3 and "supersecretvalue123" not in posts["x"]["error"]
    assert posts["tiktok"]["status"] == "not_connected"
    assert sum("TikTok: not connected" in n for n in notes) == 1 and sum("gave up" in n for n in notes) == 1
    assert s["publish"]["k"]["finished"] and s["clips"]["k"]["posts"]["youtube"]["url"] == "https://youtube.example/p"

    # A clip approved from before auto-publishing (no stored file): owner told once, nothing posted.
    old = {"publish": {"o": {"campaign": "C", "caption": "c"}}}
    publisher.run_queue(old, camp, lambda job, text: notes.append(text))
    publisher.run_queue(old, camp, lambda job, text: notes.append(text))
    assert old["publish"]["o"]["posts"]["x"]["status"] == "manual" and sum("before auto-publishing" in n for n in notes) == 1

    # Saved right after each upload (a crash later in the run can't cause a second post).
    saves = []
    s3 = {"publish": {"z": {"campaign": "C", "caption": "Line one\nline two\n\n#C", "file_ref": "supabase:clips/z.mp4"}}}
    yt.calls.clear()
    publisher.run_queue(s3, camp, lambda job, text: None, save=lambda st: saves.append(st["publish"]["z"]["posts"].get("youtube", {}).get("status")))
    assert "posted" in saves and yt.calls[0][1] == "Line one\nline two\n\n#C #Shorts"  # edited multi-line caption kept whole

    # A Postiz outage is a failed try, not "not connected"; a platform rejection after upload is reported once.
    publisher.backend_for = lambda p: (_ for _ in ()).throw(RuntimeError("Postiz 429"))
    s4 = {"publish": {"w": {"campaign": "C", "caption": "c\n\n#C", "file_ref": "supabase:clips/u.mp4"}}}
    publisher.run_queue(s4, camp, lambda job, text: None)
    assert s4["publish"]["w"]["posts"]["tiktok"]["status"] == "queued" and s4["publish"]["w"]["posts"]["tiktok"]["tries"] == 1
    class Rej(Fake):
        def resolve(self, platform, post): raise publisher.Rejected("TikTok rejected: spam")
    publisher.by_name = lambda n: Rej()
    s5 = {"publish": {"v": {"campaign": "C", "caption": "c", "file_ref": "supabase:clips/u.mp4", "posts": {
        "x": {"status": "processing", "backend": "fake", "tries": 1, "at": "2026-12-09T00:00:00Z"}}}}}
    publisher.backend_for = lambda p: None
    n5 = []
    publisher.run_queue(s5, camp, lambda job, text: n5.append(text))
    assert s5["publish"]["v"]["posts"]["x"]["status"] == "gave_up" and "spam" in n5[0] and s5["publish"]["v"]["finished"]
    class Blip(Fake):  # a network error while asking is not a rejection: it may be live, ask again
        def resolve(self, platform, post): raise RuntimeError("502 Bad Gateway")
    publisher.by_name = lambda n: Blip()
    s6 = {"publish": {"u": {"campaign": "C", "caption": "c", "file_ref": "r", "platforms": ["x"], "posts": {
        "x": {"status": "processing", "backend": "fake", "tries": 1, "at": _now()}}}}}
    publisher.run_queue(s6, camp, lambda job, text: None)
    assert s6["publish"]["u"]["posts"]["x"]["status"] == "processing" and not s6["publish"]["u"].get("finished")
    publisher.by_name = lambda n: yt if n == "fake" else None

    # Analytics + estimate (CPM campaign, 20k views on one platform = $20).
    publisher.refresh_stats(s, camp)
    assert s["clips"]["k"]["views"]["youtube"]["views"] == 20000 and s["clips"]["k"]["earnings_est_usd"] == 20.0
    assert publisher.refresh_stats(s, camp) == 0  # not again within 6 hours
    s["stats_at"] = 0
    s["publish"]["k"]["posts"]["youtube"]["at"] = "2026-01-01T00:00:00Z"
    s["clips"]["k"]["views"] = {}
    publisher.refresh_stats(s, camp)
    assert s["clips"]["k"]["views"] == {}  # posts older than 30 days are no longer polled (quota / X cost)
    s["publish"]["k"]["approved_at"] = "2026-01-01T00:00:00Z"
    old_jobs = {"publish": {"k": s["publish"]["k"], "new": {"finished": True, "approved_at": _now()}}}
    publisher.forget_old(old_jobs)
    assert list(old_jobs["publish"]) == ["new"]
    assert publisher.estimate({"payment": {"type": "pool"}}, {}) is None

    # Submission: without a Whop token the owner gets one message with a button; never marked submitted on its own.
    sent = []
    tg = lambda m, **kw: sent.append(kw["data"]) or {}  # noqa: E731
    assert submit.run(s, camp, tg, "42") == 1 and submit.run(s, camp, tg, "42") == 0
    assert "sb:k.youtube" in sent[0]["reply_markup"] and "https://youtube.example/p" in sent[0]["text"]
    assert posts["youtube"]["submission"]["status"] == "asked"
    assert submit.mark_submitted(s, "k.youtube") and posts["youtube"]["submission"]["status"] == "submitted"

    # Whop API route: recorded with Whop's own id.
    posts["youtube"]["submission"] = {}
    camp[0]["whop_bounty_id"] = "bnty_1"
    os.environ["WHOP_USER_TOKEN"] = "whoptoken-abcdef"
    class R:
        status_code = 201
        def json(self): return {"id": "bsub_9", "status": "pending"}
    seen = {}
    submit.requests.post = lambda url, **kw: seen.update(url=url, **kw) or R()
    submit.run(s, camp, tg, "42")
    assert posts["youtube"]["submission"]["ref"] == "bsub_9" and seen["json"]["deliverable"]["urls"] == ["https://youtube.example/p"]
    assert seen["url"].endswith("/bounty_submissions")

    # Private posts (unaudited apps) are not submitted.
    s2 = {"publish": {"p": {"campaign": "C", "caption": "c", "posts": {"tiktok": {"status": "posted", "url": "u", "privacy": "SELF_ONLY"}}}}}
    assert submit.run(s2, camp, tg, "42") == 0

# Telegram controls: edit caption, redo, approve -> publish queue.
import clipper  # noqa: E402
clipper.CHAT, clipper.save_state = "42", (lambda st: None)
clipper.publisher.drop = lambda key: None
st = {"tg_offset": 0, "done": {}, "pending": {
    "a": {"campaign": "C", "caption": "old\n\n#C", "msg_id": 100, "file_ref": "supabase:clips/a.mp4", "platforms": ["youtube"], "layout": "split",
          "moment": {"id": "m1", "url": "u", "title": "t", "who": "w", "views": 1, "section": None}},
    "b": {"campaign": "C", "caption": "x\n\n#C", "msg_id": 101, "layout": "full", "moment": {"id": "m2", "url": "u2"}}}}
replies, script = [], [
    [{"update_id": 1, "callback_query": {"id": "q", "data": "ed:a", "message": {"chat": {"id": 42}, "message_id": 100}}}],
    [{"update_id": 2, "message": {"chat": {"id": 42}, "message_id": 102, "text": "No way he hit that https://x.y",
                                  "reply_to_message": {"message_id": 777}}},
     {"update_id": 3, "callback_query": {"id": "q", "data": "rd:b", "message": {"chat": {"id": 42}, "message_id": 101}}},
     {"update_id": 4, "callback_query": {"id": "q", "data": "ok:a", "message": {"chat": {"id": 42}, "message_id": 100}}}]]
def fake_tg(method, **kw):
    replies.append(kw.get("data", {}))
    if method == "getUpdates":
        return script.pop(0)
    return {"message_id": 777} if method == "sendMessage" else {}
clipper.tg = fake_tg
clipper.handle_telegram(st, [{"name": "C", "tags": ["#C"]}])
clipper.handle_telegram(st, [{"name": "C", "tags": ["#C"]}])
assert st["publish"]["a"]["caption"] == "No way he hit that https://x.y\n\n#C", st["publish"]["a"]  # reply = caption, not a link paste
assert not st.get("asks") and st["publish"]["a"]["file_ref"] == "supabase:clips/a.mp4" and st["publish"]["a"]["platforms"] == ["youtube"]
assert st["done"]["b"]["status"] == "redo" and st["redo"][0]["moment"]["layout"] == "fit" and st["redo"][0]["moment"]["id"] == "m2#redo-fit"
assert any("Approved for: " in r.get("text", "") and "Only these" in r.get("text", "") for r in replies)

# A link pasted as a reply to a clip is still a link to clip (not a caption); Edit/Redo on a finished clip says so.
st["pending"]["c"] = {"campaign": "C", "caption": "c\n\n#C", "msg_id": 200}
replies.clear()
script.append([{"update_id": 5, "message": {"chat": {"id": 42}, "message_id": 201, "text": "https://twitch.tv/videos/1",
                                            "reply_to_message": {"message_id": 200}}},
               {"update_id": 6, "callback_query": {"id": "q", "data": "ed:a", "message": {"chat": {"id": 42}, "message_id": 100}}}])
clipper.handle_telegram(st, [{"name": "C", "tags": ["#C"]}])
assert st["pending"]["c"]["caption"] == "c\n\n#C" and list(st["asks"].values())[0]["url"] == "https://twitch.tv/videos/1"
assert any("already approved" in r.get("text", "") for r in replies)
# Postiz read-back: PUBLISHED gives the live link, ERROR raises with the platform's reason; one list call per run.
calls = []
class PR:
    status_code = 200
    def __init__(self, d): self.d = d
    def json(self): return self.d
publisher.requests.get = lambda url, **kw: calls.append(url) or PR({"posts": [
    {"id": "p1", "state": "PUBLISHED", "releaseURL": "https://www.tiktok.com/@c/video/1"},
    {"id": "p2", "state": "ERROR", "error": "Daily active user quota reached"}]})
os.environ["POSTIZ_API_KEY"] = "postizkey-123456"
pz = publisher.Postiz()
assert pz.resolve("tiktok", {"id": "p1", "status": "processing"})["url"] == "https://www.tiktok.com/@c/video/1"
try:
    pz.resolve("tiktok", {"id": "p2", "status": "processing"}); raise AssertionError("ERROR state must raise")
except RuntimeError as e:
    assert "quota" in str(e)
assert pz.resolve("x", {"id": "p3", "status": "processing"})["status"] == "processing" and len(calls) == 1
# Private clip store (Supabase): bucket must be private, no URL is stored, signed URLs only on demand, cleanup.
os.environ.update(SUPABASE_URL="https://proj.supabase.co", SUPABASE_SERVICE_KEY="service-key-123456")
calls2, bucket = [], {"public": True}
class SR:
    def __init__(self, d, code=200): self.d, self.status_code, self.content, self.text = d, code, b"vid", ""
    def json(self): return self.d
def sget(url, **kw):
    calls2.append(("GET", url)); return SR(bucket) if "/bucket/" in url else SR({})
def spost(url, **kw):
    calls2.append(("POST", url))
    if "/object/sign/" in url:
        assert kw["json"]["expiresIn"] == 3600
        return SR({"signedURL": "/object/sign/clips/k.mp4?token=abc"})
    if "/object/list/" in url:
        fresh = _t.strftime("%Y-%m-%dT%H:%M:%S", _t.gmtime())
        return SR([{"name": "p.mp4", "created_at": fresh}, {"name": "old.mp4", "created_at": "2026-01-01T00:00:00"},
                   {"name": "gone.mp4", "created_at": _t.strftime("%Y-%m-%dT%H:%M:%S", _t.gmtime(_t.time() - 5 * 3600))},
                   {"name": "justmade.mp4", "created_at": fresh}])
    return SR({"Key": "clips/k.mp4"})
deleted2 = []
import time as _t  # noqa: E402
publisher.requests.get, publisher.requests.post = sget, spost
publisher.requests.delete = lambda url, **kw: deleted2.extend(kw["json"]["prefixes"]) or SR({})
store = publisher.Store()
with tempfile.TemporaryDirectory() as d:
    f = pathlib.Path(d) / "c.mp4"
    f.write_bytes(b"v")
    publisher.STORE = store
    try:
        publisher.stash(f, "k"); raise AssertionError("public bucket must be refused")
    except RuntimeError as e:
        assert "PUBLIC" in str(e)
    bucket["public"] = False
    ref = publisher.stash(f, "k")
    assert ref == "supabase:clips/k.mp4" and "http" not in ref  # a reference, never a URL
    assert store.signed_url(ref) == "https://proj.supabase.co/storage/v1/object/sign/clips/k.mp4?token=abc"
    assert store.get(ref, pathlib.Path(d) / "back.mp4").read_bytes() == b"vid"
assert publisher.prune({"pending": {"p": {}, "old": {}}, "publish": {}}) == 2 and sorted(deleted2) == ["gone.mp4", "old.mp4"]
for k in ("SUPABASE_URL", "SUPABASE_SERVICE_KEY"):
    del os.environ[k]
assert publisher.stash(pathlib.Path("x"), "k") is None  # no private store: nothing uploaded anywhere

# Distribution: only the campaign's listed platforms, shown on the clip; approval covers only what was shown.
allowed, text = publisher.distribution({"platforms": ["TikTok", "Instagram Reels", "YouTube Shorts", "Facebook"]})
assert allowed == ["tiktok", "instagram", "youtube"] and "X: no" in text and "TikTok: yes" in text and "Facebook" in text
assert publisher.distribution({})[0] == [] and "publishes nowhere" in publisher.distribution({})[1]
assert publisher.job_platforms({"platforms": ["youtube", "x"]}, {"platforms": ["YouTube Shorts", "TikTok"]}) == ["youtube"]
assert publisher.job_platforms({}, {"platforms": ["X"]}) == ["x"] and publisher.job_platforms({}, {}) == []

# Instagram direct gets a temporary signed URL; no other platform does, and none without the private store.
got = {}
class IG(Fake):
    name = "instagram-api"
    def publish(self, platform, video, text, meta):
        got[platform] = meta.get("signed_url"); return {"id": "1", "url": "u", "status": "posted"}
ig = IG()
publisher.DIRECT["instagram"] = ig
publisher.backend_for = lambda p: ig
publisher.fetch = lambda item, dst, tg_file=None: pathlib.Path("x")
os.environ.update(SUPABASE_URL="https://proj.supabase.co", SUPABASE_SERVICE_KEY="service-key-123456")
publisher.requests.post = spost
publisher.run_queue({"publish": {"k": {"campaign": "C", "caption": "c", "file_ref": "supabase:clips/k.mp4", "platforms": ["instagram", "x"]}}},
                    [{"name": "C", "platforms": ["Instagram Reels", "X"]}], lambda job, text: None)
assert got["instagram"].startswith("https://proj.supabase.co/storage/v1/object/sign/") and got["x"] is None
for k in ("SUPABASE_URL", "SUPABASE_SERVICE_KEY"):
    del os.environ[k]

# Instagram: once media_publish succeeded, a failed link lookup leaves it "processing" (never uploaded twice).
real_ig = publisher.Instagram()
os.environ.update(IG_USER_ID="1", IG_ACCESS_TOKEN="igtoken-123456")
seq = []
def igpost(url, **kw):
    seq.append(url); return SR({"id": "c1"} if url.endswith("/media") else {"id": "m1"})
def igget(url, **kw):
    if kw.get("params", {}).get("fields") == "permalink":
        return SR({"error": "boom"}, 500)
    return SR({"status_code": "FINISHED"})
SR.request = type("Q", (), {"method": "GET"})()
SR.url = "https://graph.facebook.com/x"
publisher.requests.post, publisher.requests.get = igpost, igget
post = real_ig.publish("instagram", "v", "t", {"signed_url": "https://signed"})
assert post == {"id": "m1", "url": None, "status": "processing"} and sum(u.endswith("/media_publish") for u in seq) == 1
# Instagram direct is skipped without the private store (falls to Postiz or "not connected").
publisher.backend_for = publisher.__dict__["_orig_backend_for"]
os.environ.pop("POSTIZ_API_KEY", None)
assert publisher.backend_for("instagram") is None
for k in ("IG_USER_ID", "IG_ACCESS_TOKEN"):
    del os.environ[k]

# Test mode (the default): YouTube private, Instagram/X held and never posted later; distribution says so.
os.environ.pop("PUBLISH_MODE")
assert publisher.mode() == "test" and "TEST MODE" in publisher.distribution({"platforms": ["X"]})[1]
seen_meta = {}
class T(Fake):
    def publish(self, platform, video, text, meta):
        seen_meta[platform] = meta; return {"id": "1", "url": "u", "status": "posted", "privacy": meta["visibility"]}
tb = T()
publisher.backend_for = lambda p: tb
publisher.fetch = lambda item, dst, tg_file=None: pathlib.Path("x")
tm = {"publish": {"t": {"campaign": "C", "caption": "c", "file_ref": "r", "platforms": ["youtube", "x", "instagram"]}}}
tnotes = []
cc = [{"name": "C", "platforms": ["YouTube Shorts", "X", "Instagram Reels"]}]
publisher.run_queue(tm, cc, lambda job, text: tnotes.append(text))
posts_t = tm["publish"]["t"]["posts"]
assert seen_meta["youtube"]["visibility"] == "private" and seen_meta["youtube"]["test"] is True
assert posts_t["x"]["status"] == posts_t["instagram"]["status"] == "held_test" and list(seen_meta) == ["youtube"]
os.environ["PUBLISH_MODE"] = "live"
publisher.run_queue(tm, cc, lambda job, text: tnotes.append(text))
assert list(seen_meta) == ["youtube"]  # switching to live later never posts a clip approved in test mode
assert submit.run(tm, cc, lambda m, **kw: None, "42") == 0  # private test posts are not submitted

# Instagram token: the private table's copy is used and refreshed weekly; the refreshed token is saved there.
os.environ.update(SUPABASE_URL="https://proj.supabase.co", SUPABASE_SERVICE_KEY="sb_secret_abcdef123456", IG_ACCESS_TOKEN="igsecret-original")
publisher.STORE = publisher.Store()
saved_tok, hdrs = {}, []
def tget(url, **kw):
    hdrs.append(kw.get("headers", {}))
    if "/rest/v1/app_tokens" in url:
        return SR([{"value": "igsecret-stored", "updated_at": "2026-01-01T00:00:00+00:00"}])
    if "refresh_access_token" in url:
        assert kw["params"]["access_token"] == "igsecret-stored"
        return SR({"access_token": "igsecret-refreshed", "expires_in": 5184000})
    return SR({"username": "clippingcartelhq"})
publisher.requests.get = tget
publisher.requests.post = lambda url, **kw: saved_tok.update(kw["json"]) or SR({})
assert publisher.Instagram().whoami() == "@clippingcartelhq"
assert saved_tok["name"] == "instagram" and saved_tok["value"] == "igsecret-refreshed"
assert all("Authorization" not in h for h in hdrs if "apikey" in h)  # new sb_secret_ keys go in apikey only
assert "graph.instagram.com" in publisher.Instagram().API
for k in ("SUPABASE_URL", "SUPABASE_SERVICE_KEY", "IG_ACCESS_TOKEN"):
    del os.environ[k]

# YouTube connection check: names the channel and proves both permissions were granted, without uploading.
os.environ.update(YOUTUBE_CLIENT_ID="cid", YOUTUBE_CLIENT_SECRET="csec", YOUTUBE_REFRESH_TOKEN="rtok")
yt_scope = ["https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"]
yt_urls = []
def ytpost(url, **kw):
    yt_urls.append(url)
    if url.endswith("/token"):
        return SR({"access_token": "ya29.secret"})
    assert url.endswith("/tokeninfo") and kw["data"]["access_token"] == "ya29.secret"
    return SR({"scope": yt_scope[0]})
publisher.requests.post = ytpost
publisher.requests.get = lambda url, **kw: yt_urls.append(url) or SR({"items": [{"snippet": {"title": "ClippingCartelHQ"}}]})
assert publisher.YouTube().whoami() == "ClippingCartelHQ (permissions: upload + read)"
assert not any("upload/youtube" in u or "secret" in u for u in yt_urls)  # no upload, no token in a URL
yt_scope[0] = "https://www.googleapis.com/auth/youtube.readonly"
try:
    publisher.YouTube().whoami(); raise AssertionError("missing upload scope not caught")
except publisher.Rejected as e:
    assert "upload" in str(e) and "ClippingCartelHQ" in str(e)
for k in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"):
    del os.environ[k]

# Redo queue: an entry leaves only once handled.
rs = {"redo": [{"campaign": "C", "moment": {"id": "m#redo-fit"}}, {"campaign": "C", "moment": {"id": "n#redo-full"}}]}
clipper.done_redo(rs, {"id": "m#redo-fit"})  # not marked as a redo moment: untouched
assert len(rs["redo"]) == 2
clipper.done_redo(rs, {"id": "m#redo-fit", "redo": True})
assert [r["moment"]["id"] for r in rs["redo"]] == ["n#redo-full"]
# Private publishing test: YouTube upload forced private (even with PUBLISH_MODE=live), Instagram sign-in only.
import publish_test  # noqa: E402
os.environ["PUBLISH_MODE"] = "live"
calls_pt, msgs_pt = {}, []
class PY(publisher.Backend):
    name = "y"
    def available(self): return True
    def whoami(self): return "ClippingCartelHQ"
    def publish(self, platform, video, text, meta):
        calls_pt[platform] = meta; return {"id": "v1", "url": "https://www.youtube.com/shorts/v1", "privacy": meta["visibility"]}
class PI(PY):
    def whoami(self): return "@clippingcartelhq"
    def publish(self, *a): raise AssertionError("Instagram must never be posted in the private test")
class Off(publisher.Backend):
    def available(self): return False
publisher.DIRECT.update(youtube=PY(), instagram=PI(), x=Off(), tiktok=Off())
publish_test.tg = lambda m, **kw: msgs_pt.append(kw["data"]["text"])
assert publish_test.main() == 0
assert calls_pt["youtube"]["visibility"] == "private" and list(calls_pt) == ["youtube"]
assert "https://www.youtube.com/shorts/v1 [private]" in msgs_pt[0] and "@clippingcartelhq" in msgs_pt[0], msgs_pt
assert os.environ["PUBLISH_MODE"] == "test"
print("publish tests passed")
