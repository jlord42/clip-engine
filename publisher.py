"""Unified publishing: one approved clip -> every platform its campaign allows, through whichever connection is set up.

Each platform has a direct, official-API backend (free or pay-per-use) and can also go through Postiz (one paid
service that already holds approved TikTok/YouTube/Instagram/X apps). The first backend whose credentials exist is
used. Nothing here runs without the owner's Approve press: clipper.handle_telegram only queues approved clips.

Honesty rules: a post is recorded as "posted" only with the id the platform returned; a URL only when the platform
or Postiz gave one. A platform with no connection is reported as "not connected", never skipped silently.

Credentials come from environment variables (GitHub Actions secrets). They are never printed: `scrub` hides them.
"""
import base64
import hashlib
import hmac
import json
import os
import pathlib
import secrets
import time
import urllib.parse

import requests

ROOT = pathlib.Path(__file__).parent
WORK = ROOT / "work"
ENV = os.environ.get

# campaigns.json platform names -> internal ids
PLATFORMS = {"TikTok": "tiktok", "Instagram Reels": "instagram", "Instagram": "instagram",
             "YouTube Shorts": "youtube", "YouTube": "youtube", "X": "x"}
NAMES = {"tiktok": "TikTok", "instagram": "Instagram", "youtube": "YouTube Shorts", "x": "X"}
MAX_TRIES = 3


class Rejected(RuntimeError):
    """The platform (or Postiz) definitely refused the post. Anything else while waiting is retried."""


def scrub(text):
    """Remove every credential value from text before it is logged or sent to Telegram."""
    text = str(text)
    for k, v in os.environ.items():
        if v and len(v) >= 8 and any(w in k for w in ("TOKEN", "SECRET", "KEY", "PASSWORD")):
            text = text.replace(v, "***")
    return text


def ok(r):
    if r.status_code >= 400:
        raise RuntimeError(f"{r.request.method} {r.url.split('?')[0]} -> {r.status_code}: {scrub(r.text[:400])}")
    return r


# ---------- captions per platform ----------

def hashtags(tags):
    return [t for t in tags if t.startswith("#")]


def post_text(platform, headline, tags, extra_tags=()):
    """Platform-specific post text built from the clip's hook line and the campaign's required tags.
    Required tags are never cut; the headline is shortened instead."""
    tags = list(dict.fromkeys(list(tags) + list(extra_tags)))
    tail = " ".join(tags)
    if platform == "x":  # 280 characters, a link would count 23
        room = 280 - len(tail) - 2
        head = headline if len(headline) <= room else headline[:max(0, room - 1)].rstrip() + "…"
        return f"{head}\n\n{tail}".strip()
    if platform == "youtube":
        return f"{headline}\n\n{tail} #Shorts".strip()
    limit = 2200  # TikTok and Instagram captions
    return f"{headline[:limit - len(tail) - 2]}\n\n{tail}".strip()


def youtube_title(headline, tags):
    """Title max 100 characters; the first required hashtag goes in the title so the campaign tag is visible."""
    tag = next(iter(hashtags(tags)), "")
    room = 100 - len(tag) - 1 - len(" #Shorts")
    head = headline if len(headline) <= room else headline[:room - 1].rstrip() + "…"
    return f"{head} {tag} #Shorts".replace("  ", " ").strip()


# ---------- backends ----------

class Backend:
    name = "?"
    platforms = ()
    needs = ()  # environment variables that must all be set

    def available(self):
        return all(ENV(k) for k in self.needs)

    def publish(self, platform, video, text, meta):
        """Upload + publish. Returns {"id", "url" (or None until known), "status": "posted"|"processing"}."""
        raise NotImplementedError

    def resolve(self, platform, post):
        """Fill in a URL or final status for a post still processing. Returns the updated post."""
        return post

    def stats(self, platform, post):
        """{"views", "likes", "comments", "shares"} where the platform gives them, else {}."""
        return {}


class YouTube(Backend):
    """YouTube Data API v3 videos.insert. Unaudited Google projects can only upload PRIVATE videos: we detect it."""
    name, platforms = "youtube-api", ("youtube",)
    needs = ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")

    def token(self):
        r = ok(requests.post("https://oauth2.googleapis.com/token", timeout=30, data={
            "client_id": ENV("YOUTUBE_CLIENT_ID"), "client_secret": ENV("YOUTUBE_CLIENT_SECRET"),
            "refresh_token": ENV("YOUTUBE_REFRESH_TOKEN"), "grant_type": "refresh_token"}))
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    def publish(self, platform, video, text, meta):
        h = self.token()
        body = {"snippet": {"title": meta["title"], "description": text, "categoryId": meta.get("yt_category", "20"),
                            "tags": [t.lstrip("#") for t in meta.get("tags", [])][:15]},
                "status": {"privacyStatus": meta.get("visibility", "public"), "selfDeclaredMadeForKids": False}}
        size = pathlib.Path(video).stat().st_size
        r = ok(requests.post("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                             headers={**h, "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)},
                             json=body, timeout=60))
        with open(video, "rb") as f:
            v = ok(requests.put(r.headers["Location"], data=f, headers={**h, "Content-Type": "video/mp4"}, timeout=600)).json()
        privacy = v.get("status", {}).get("privacyStatus")
        post = {"id": v["id"], "url": f"https://www.youtube.com/shorts/{v['id']}", "status": "posted", "privacy": privacy}
        if privacy != meta.get("visibility", "public"):
            post["warning"] = f"YouTube made it {privacy} (Google project not audited yet)"
        return post

    SCOPES = {"https://www.googleapis.com/auth/youtube.upload": "upload",
              "https://www.googleapis.com/auth/youtube.readonly": "read"}

    def whoami(self):
        h = self.token()
        r = ok(requests.get("https://www.googleapis.com/youtube/v3/channels", headers=h, timeout=30,
                            params={"part": "snippet", "mine": "true"})).json()
        name = ", ".join(c["snippet"]["title"] for c in r.get("items", [])) or "no channel on this Google account"
        # Google's tokeninfo lists the scopes this sign-in granted (the token goes in a header, never in a URL or log)
        info = ok(requests.post("https://oauth2.googleapis.com/tokeninfo", timeout=30,
                                data={"access_token": h["Authorization"].split(" ", 1)[1]})).json()
        granted = set((info.get("scope") or "").split())
        missing = [v for k, v in self.SCOPES.items() if k not in granted]
        if missing:
            raise Rejected(f"signed in as {name}, but missing permission: {', '.join(missing)}; redo the sign-in with both scopes")
        return f"{name} (permissions: upload + read)"

    def stats(self, platform, post):
        r = ok(requests.get("https://www.googleapis.com/youtube/v3/videos", headers=self.token(), timeout=30,
                            params={"part": "statistics,status", "id": post["id"]})).json()
        if not r.get("items"):
            return {"removed": True}
        s, st = r["items"][0]["statistics"], r["items"][0]["status"]
        return {"views": int(s.get("viewCount", 0)), "likes": int(s.get("likeCount", 0)),
                "comments": int(s.get("commentCount", 0)), "privacy": st.get("privacyStatus")}


class Instagram(Backend):
    """Instagram API. Default: "Instagram Login" (graph.instagram.com) with the 60-day token generated in the Meta
    app dashboard; no Facebook Page needed. The token is refreshed weekly and the new one kept in the private
    Supabase table app_tokens (never in the repo). IG_LOGIN=facebook switches to the Facebook-Page variant.
    Reels need the video at a URL: a 1-hour signed URL from the private store."""
    name, platforms = "instagram-api", ("instagram",)
    needs = ("IG_ACCESS_TOKEN",)
    REFRESH_DAYS = 7

    @property
    def API(self):
        host = "graph.facebook.com" if ENV("IG_LOGIN") == "facebook" else "graph.instagram.com"
        return f"https://{host}/{ENV('IG_API_VERSION', 'v23.0')}"

    def user(self):
        return ENV("IG_USER_ID") or "me"

    def token(self):
        """Newest token: the private store's copy if there is one, else the GitHub secret. Refreshed weekly."""
        tok, age = ENV("IG_ACCESS_TOKEN"), None
        if TOKENS.available():
            try:
                row = TOKENS.get("instagram")
                if row:
                    tok, age = row["value"], age_days(row["updated_at"][:19] + "Z")
            except Exception as e:
                print(f"Token store read failed: {scrub(e)[:200]}")
            if ENV("IG_LOGIN") != "facebook" and (age is None or age > self.REFRESH_DAYS):
                try:
                    r = ok(requests.get("https://graph.instagram.com/refresh_access_token", timeout=30,
                                        params={"grant_type": "ig_refresh_token", "access_token": tok})).json()
                    tok = r["access_token"]
                    TOKENS.set("instagram", tok)
                except Exception as e:
                    print(f"Instagram token refresh failed (the current token still works until it expires): {scrub(e)[:200]}")
        return {"access_token": tok}

    def whoami(self):
        r = ok(requests.get(f"{self.API}/{self.user()}", params={**self.token(), "fields": "username"}, timeout=30)).json()
        return "@" + r.get("username", "?")

    def publish(self, platform, video, text, meta):
        if not meta.get("signed_url"):
            raise RuntimeError("Instagram direct needs private storage (Supabase) to hand it a temporary signed URL")
        tok = self.token()
        c = ok(requests.post(f"{self.API}/{self.user()}/media", timeout=60, data={
            **tok, "media_type": "REELS", "video_url": meta["signed_url"], "caption": text, "share_to_feed": "true"})).json()
        for _ in range(30):  # Meta: poll about once every 10-60 s, up to 5 minutes
            st = ok(requests.get(f"{self.API}/{c['id']}", params={**tok, "fields": "status_code,status"}, timeout=30)).json()
            if st.get("status_code") == "FINISHED":
                break
            if st.get("status_code") in ("ERROR", "EXPIRED"):
                raise Rejected(f"Instagram processing {st.get('status_code')}: {st.get('status')}")
            time.sleep(10)
        else:
            raise RuntimeError("Instagram still processing after 5 minutes")
        m = ok(requests.post(f"{self.API}/{self.user()}/media_publish", data={**tok, "creation_id": c["id"]}, timeout=60)).json()
        return self.resolve(platform, {"id": m["id"], "url": None, "status": "processing"})  # it is live from here

    def resolve(self, platform, post):
        try:
            link = ok(requests.get(f"{self.API}/{post['id']}", timeout=30,
                                   params={**self.token(), "fields": "permalink"})).json()
            post.update(url=link.get("permalink"), status="posted")
        except Exception as e:  # live but link unknown: ask again next run, never upload again
            print(f"Instagram permalink lookup failed: {scrub(e)[:200]}")
        return post

    def stats(self, platform, post):
        r = ok(requests.get(f"{self.API}/{post['id']}/insights", timeout=30,
                            params={**self.token(), "metric": "views,likes,comments,shares,saved"})).json()
        return {d["name"]: d["values"][0]["value"] for d in r.get("data", [])}


def oauth1_header(method, url, key, secret, token, token_secret, params=None, nonce=None, ts=None):
    """OAuth 1.0a HMAC-SHA1 (RFC 5849). JSON and multipart bodies are not signed, query parameters are."""
    o = {"oauth_consumer_key": key, "oauth_nonce": nonce or secrets.token_hex(16), "oauth_signature_method": "HMAC-SHA1",
         "oauth_timestamp": str(ts or int(time.time())), "oauth_token": token, "oauth_version": "1.0"}
    q = lambda s: urllib.parse.quote(str(s), safe="~")  # noqa: E731
    base_url, _, query = url.partition("?")
    allp = {**dict(urllib.parse.parse_qsl(query)), **(params or {}), **o}
    norm = "&".join(f"{k}={v}" for k, v in sorted((q(k), q(v)) for k, v in allp.items()))
    base = "&".join([method.upper(), q(base_url), q(norm)])
    sig = base64.b64encode(hmac.new(f"{q(secret)}&{q(token_secret)}".encode(), base.encode(), hashlib.sha1).digest()).decode()
    o["oauth_signature"] = sig
    return "OAuth " + ", ".join(f'{q(k)}="{q(v)}"' for k, v in sorted(o.items()))


class X(Backend):
    """X API v2 (pay-per-use credits). OAuth 1.0a user tokens from the developer portal: they do not expire."""
    name, platforms = "x-api", ("x",)
    needs = ("X_API_KEY", "X_API_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_SECRET")
    API = "https://api.x.com/2"

    def auth(self, method, url):
        return {"Authorization": oauth1_header(method, url, ENV("X_API_KEY"), ENV("X_API_SECRET"),
                                               ENV("X_ACCESS_TOKEN"), ENV("X_ACCESS_SECRET"))}

    def whoami(self):  # costs one paid "User: Read" (~$0.01): only called when X_CHECK_PAID=1
        u = f"{self.API}/users/me"
        return "@" + ok(requests.get(u, headers=self.auth("GET", u), timeout=30)).json()["data"]["username"]

    def publish(self, platform, video, text, meta):
        data = pathlib.Path(video).read_bytes()
        u = f"{self.API}/media/upload/initialize"
        mid = ok(requests.post(u, headers=self.auth("POST", u), timeout=60, json={
            "media_type": "video/mp4", "total_bytes": len(data), "media_category": "tweet_video"})).json()["data"]["id"]
        chunk = 4 * 1024 * 1024
        for i in range(0, len(data), chunk):
            u = f"{self.API}/media/upload/{mid}/append"
            ok(requests.post(u, headers=self.auth("POST", u), timeout=300,
                             data={"segment_index": str(i // chunk)}, files={"media": data[i:i + chunk]}))
        u = f"{self.API}/media/upload/{mid}/finalize"
        info = ok(requests.post(u, headers=self.auth("POST", u), timeout=60)).json().get("data", {}).get("processing_info")
        for _ in range(60):
            if not info or info.get("state") == "succeeded":
                break
            if info.get("state") == "failed":
                raise RuntimeError(f"X video processing failed: {info.get('error')}")
            time.sleep(min(30, info.get("check_after_secs", 5)))
            u = f"{self.API}/media/upload?command=STATUS&media_id={mid}"
            info = ok(requests.get(u, headers=self.auth("GET", u), timeout=30)).json().get("data", {}).get("processing_info")
        u = f"{self.API}/tweets"
        t = ok(requests.post(u, headers=self.auth("POST", u), timeout=60,
                             json={"text": text, "media": {"media_ids": [mid]}})).json()["data"]
        return {"id": t["id"], "url": f"https://x.com/i/status/{t['id']}", "status": "posted"}

    def stats(self, platform, post):
        u = f"{self.API}/tweets/{post['id']}?tweet.fields=public_metrics"
        m = ok(requests.get(u, headers=self.auth("GET", u), timeout=30)).json()["data"]["public_metrics"]
        return {"views": m.get("impression_count"), "likes": m.get("like_count"), "comments": m.get("reply_count"),
                "shares": m.get("retweet_count", 0) + m.get("quote_count", 0)}


class TikTok(Backend):
    """TikTok Content Posting API, Direct Post. Until TikTok audits the app every post is forced to SELF_ONLY
    (private); set TIKTOK_AUDITED=1 once the audit passes."""
    name, platforms = "tiktok-api", ("tiktok",)
    needs = ("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_REFRESH_TOKEN")
    API = "https://open.tiktokapis.com/v2"

    def token(self):
        r = ok(requests.post(f"{self.API}/oauth/token/", timeout=30, data={
            "client_key": ENV("TIKTOK_CLIENT_KEY"), "client_secret": ENV("TIKTOK_CLIENT_SECRET"),
            "grant_type": "refresh_token", "refresh_token": ENV("TIKTOK_REFRESH_TOKEN")})).json()
        if "access_token" not in r:
            raise RuntimeError(f"TikTok token refresh failed: {r.get('error_description') or r.get('error')}")
        return {"Authorization": f"Bearer {r['access_token']}", "Content-Type": "application/json; charset=UTF-8"}

    def whoami(self):  # scope user.info.basic
        u = ok(requests.get(f"{self.API}/user/info/", headers=self.token(), timeout=30,
                            params={"fields": "open_id,display_name"})).json()["data"]["user"]
        return str(u.get("display_name"))

    def publish(self, platform, video, text, meta):
        if ENV("TIKTOK_MODE", "inbox") != "direct":
            return self.to_inbox(video)
        h = self.token()
        info = ok(requests.post(f"{self.API}/post/publish/creator_info/query/", headers=h, timeout=30)).json()["data"]
        audited = ENV("TIKTOK_AUDITED") == "1" and not meta.get("test")
        privacy = "PUBLIC_TO_EVERYONE" if audited and "PUBLIC_TO_EVERYONE" in info.get("privacy_level_options", []) else "SELF_ONLY"
        size = pathlib.Path(video).stat().st_size
        init = ok(requests.post(f"{self.API}/post/publish/video/init/", headers=h, timeout=60, json={
            "post_info": {"title": text[:2200], "privacy_level": privacy, "disable_duet": False,
                          "disable_comment": False, "disable_stitch": False},
            "source_info": {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": size, "total_chunk_count": 1}})).json()["data"]
        with open(video, "rb") as f:
            ok(requests.put(init["upload_url"], data=f, timeout=600, headers={
                "Content-Type": "video/mp4", "Content-Range": f"bytes 0-{size - 1}/{size}"}))
        post = {"id": init["publish_id"], "url": None, "status": "processing", "privacy": privacy,
                "username": info.get("creator_username")}
        if privacy == "SELF_ONLY":
            post["warning"] = "TikTok posted it private (app not audited yet)"
        try:
            return self.resolve(platform, post)
        except Rejected:
            raise
        except Exception as e:  # uploaded: keep it "processing" so the next run only asks for its status
            print(f"TikTok status check failed: {scrub(e)[:200]}")
            return post

    def to_inbox(self, video):
        """Default TikTok route: send the video to the account's TikTok inbox (scope video.upload, no Direct Post
        audit). The owner opens the TikTok notification, checks it and taps Post, within 24 hours (TikTok's own
        consent screen, which is what TikTok's rules ask for)."""
        size = pathlib.Path(video).stat().st_size
        init = ok(requests.post(f"{self.API}/post/publish/inbox/video/init/", headers=self.token(), timeout=60, json={
            "source_info": {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": size, "total_chunk_count": 1}})).json()["data"]
        with open(video, "rb") as f:
            ok(requests.put(init["upload_url"], data=f, timeout=600, headers={
                "Content-Type": "video/mp4", "Content-Range": f"bytes 0-{size - 1}/{size}"}))
        return {"id": init["publish_id"], "url": None, "status": "processing", "inbox": True,
                "warning": "sent to your TikTok inbox: open the TikTok notification and tap Post within 24 h"}

    def resolve(self, platform, post):
        h = self.token()
        for _ in range(12 if not post.get("inbox") else 1):
            d = ok(requests.post(f"{self.API}/post/publish/status/fetch/", headers=h, timeout=30,
                                 json={"publish_id": post["id"]})).json()["data"]
            if d.get("status") == "PUBLISH_COMPLETE":
                vid = (d.get("publicaly_available_post_id") or [None])[0]  # sic: TikTok's field name
                if vid:
                    post.update(video_id=str(vid), url=f"https://www.tiktok.com/@{post.get('username')}/video/{vid}")
                post["status"] = "posted"
                return post
            if d.get("status") == "FAILED":
                raise Rejected(f"TikTok publish failed: {d.get('fail_reason')}")
            if post.get("inbox"):
                return post  # waiting for the owner to post it from the TikTok app
            time.sleep(10)
        return post  # still processing: next run asks again

    def stats(self, platform, post):
        if not post.get("video_id"):
            return {}
        h = self.token()
        r = ok(requests.post(f"{self.API}/video/query/?fields=view_count,like_count,comment_count,share_count",
                             headers=h, timeout=30, json={"filters": {"video_ids": [post["video_id"]]}})).json()
        v = (r.get("data", {}).get("videos") or [{}])[0]
        return {"views": v.get("view_count"), "likes": v.get("like_count"), "comments": v.get("comment_count"),
                "shares": v.get("share_count")}


class Postiz(Backend):
    """Postiz public API (Postiz Cloud or self-hosted). Its channels are connected once in the Postiz web app.
    Postiz publishes asynchronously; the post URL is read back on a later run."""
    name, platforms = "postiz", ("tiktok", "instagram", "youtube", "x")
    needs = ("POSTIZ_API_KEY",)
    PROVIDERS = {"tiktok": ("tiktok",), "instagram": ("instagram", "instagram-standalone"),
                 "youtube": ("youtube",), "x": ("x",)}
    _channels = None

    def api(self):
        return ENV("POSTIZ_URL", "https://api.postiz.com/public/v1").rstrip("/")

    def h(self):
        return {"Authorization": ENV("POSTIZ_API_KEY")}

    def channels(self):
        if self._channels is None:
            got = ok(requests.get(f"{self.api()}/integrations", headers=self.h(), timeout=30)).json()
            got = got.get("integrations", []) if isinstance(got, dict) else got
            Postiz._channels = [c for c in got if isinstance(c, dict) and not c.get("disabled")]
        return self._channels

    def channel(self, platform):
        return next((c for c in self.channels() if c.get("identifier", c.get("providerIdentifier")) in self.PROVIDERS[platform]), None)

    def available(self):
        return bool(ENV("POSTIZ_API_KEY"))

    def connected(self, platform):
        """True/False from Postiz's channel list. A failed request raises (an outage is not "not connected")."""
        return self.channel(platform) is not None

    def settings(self, platform, meta, ch):
        if platform == "x":
            return {"__type": "x", "who_can_reply_post": "everyone"}
        if platform == "youtube":
            return {"__type": "youtube", "title": meta["title"], "type": meta.get("visibility", "public"),
                    "selfDeclaredMadeForKids": "no"}
        if platform == "tiktok":
            return {"__type": "tiktok", "privacy_level": "SELF_ONLY" if meta.get("test") else "PUBLIC_TO_EVERYONE", "duet": True, "stitch": True,
                    "comment": True, "autoAddMusic": "no", "brand_content_toggle": False,
                    "brand_organic_toggle": False, "content_posting_method": "DIRECT_POST"}
        return {"__type": ch.get("identifier", "instagram"), "post_type": "post"}

    def publish(self, platform, video, text, meta):
        ch = self.channel(platform)
        if not ch:
            raise RuntimeError(f"no {NAMES[platform]} channel connected in Postiz")
        with open(video, "rb") as f:
            up = ok(requests.post(f"{self.api()}/upload", headers=self.h(), files={"file": (pathlib.Path(video).name, f, "video/mp4")}, timeout=600)).json()
        body = {"type": "now", "date": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()), "shortLink": False,
                "tags": [], "posts": [{"integration": {"id": ch["id"]},
                                       "value": [{"content": text, "image": [{"id": up["id"], "path": up["path"]}]}],
                                       "settings": self.settings(platform, meta, ch)}]}
        r = ok(requests.post(f"{self.api()}/posts", headers=self.h(), json=body, timeout=120)).json()
        first = r[0] if isinstance(r, list) and r else r
        return {"id": first.get("postId") or first.get("id"), "url": None, "status": "processing", "via": "postiz"}

    _listed = None  # one GET /posts per run: Postiz allows 30 API calls per hour

    def resolve(self, platform, post):
        """Read the post back (GET /posts, checked 2026-12-09): `state` QUEUE/PUBLISHED/ERROR/DRAFT, `releaseURL`
        = the live post's link, `error` = the platform's rejection message."""
        if Postiz._listed is None:
            day = 86400
            r = ok(requests.get(f"{self.api()}/posts", headers=self.h(), timeout=30, params={
                "startDate": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(time.time() - 7 * day)),
                "endDate": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(time.time() + day))})).json()
            Postiz._listed = {p.get("id"): p for p in (r.get("posts", []) if isinstance(r, dict) else r or [])}
        p = Postiz._listed.get(post["id"])
        if not p:
            return post
        if p.get("state") == "ERROR":
            raise Rejected(f"{NAMES[platform]} rejected it via Postiz: {scrub(p.get('error') or 'no reason given')}")
        if p.get("state") == "PUBLISHED":
            post.update(status="posted", url=p.get("releaseURL") or None)
        return post


DIRECT = {"youtube": YouTube(), "instagram": Instagram(), "x": X(), "tiktok": TikTok()}
POSTIZ = Postiz()


def backend_for(platform):
    """Direct API first (free), Postiz second. None = not connected."""
    if DIRECT[platform].available() and (platform != "instagram" or STORE.available()):
        return DIRECT[platform]  # Instagram direct needs the private store for its signed link
    if POSTIZ.available() and POSTIZ.connected(platform):
        return POSTIZ
    return None


def by_name(name):
    return POSTIZ if name == "postiz" else next((b for b in DIRECT.values() if b.name == name), None)


def health():
    """One line per platform: which connection would be used. For the run log and /status."""
    out = {}
    for p in NAMES:
        try:
            b = backend_for(p)
            out[p] = b.name if b else "not connected"
        except Exception as e:
            out[p] = f"error: {scrub(e)[:120]}"
    return out


# ---------- clip store: keep the rendered file between "sent for approval" and "approved" ----------
# GitHub Actions runners are thrown away after each run, so the finished clip must be kept somewhere private.
# 1. Supabase Storage, PRIVATE bucket (free plan: 1 GB, 50 MB per file). Nothing in it has a public URL: the run
#    reads it with the service key, and a platform that must fetch the video itself (Instagram) gets a signed URL
#    valid for SIGNED_URL_SECONDS. The bucket is checked to be private before every upload; a public bucket is
#    refused. Files are deleted after publishing/rejection, and anything older than RETENTION_DAYS.
# 2. Without Supabase: the bot's own Telegram copy (private chat; bots can read back files up to 20 MB).
# Never a public repository, release or branch.

SIGNED_URL_SECONDS = 3600
RETENTION_DAYS = 7


class Store:
    def __init__(self):
        self.url = (ENV("SUPABASE_URL") or "").rstrip("/")
        self.bucket = ENV("SUPABASE_BUCKET", "clips")
        self._checked = False

    def available(self):
        return bool(self.url and ENV("SUPABASE_SERVICE_KEY"))

    def h(self, **extra):
        k = ENV("SUPABASE_SERVICE_KEY")
        # Legacy service_role keys are JWTs and go in both headers; new sb_secret_ keys are not JWTs: apikey only.
        return {"apikey": k, **({} if k.startswith("sb_") else {"Authorization": f"Bearer {k}"}), **extra}

    def ensure_private(self):
        """Create the bucket private if missing; refuse to store anything if it is public."""
        if self._checked:
            return
        r = requests.get(f"{self.url}/storage/v1/bucket/{self.bucket}", headers=self.h(), timeout=30)
        if r.status_code in (400, 404):
            ok(requests.post(f"{self.url}/storage/v1/bucket", headers=self.h(), timeout=30,
                             json={"id": self.bucket, "name": self.bucket, "public": False,
                                   "file_size_limit": 50 * 1024 * 1024, "allowed_mime_types": ["video/mp4"]}))
            r = requests.get(f"{self.url}/storage/v1/bucket/{self.bucket}", headers=self.h(), timeout=30)
        if ok(r).json().get("public") is not False:
            raise RuntimeError(f"Supabase bucket '{self.bucket}' is PUBLIC: refusing to store clips there")
        self._checked = True

    def put(self, path, key):
        self.ensure_private()
        with open(path, "rb") as f:
            ok(requests.post(f"{self.url}/storage/v1/object/{self.bucket}/{key}.mp4", data=f, timeout=600,
                             headers=self.h(**{"Content-Type": "video/mp4", "x-upsert": "true"})))
        return f"supabase:{self.bucket}/{key}.mp4"

    def get(self, ref, dst):
        bucket_path = ref.removeprefix("supabase:")
        r = ok(requests.get(f"{self.url}/storage/v1/object/{bucket_path}", headers=self.h(), timeout=300))
        pathlib.Path(dst).write_bytes(r.content)
        return dst

    def signed_url(self, ref, seconds=SIGNED_URL_SECONDS):
        bucket_path = ref.removeprefix("supabase:")
        r = ok(requests.post(f"{self.url}/storage/v1/object/sign/{bucket_path}", headers=self.h(), timeout=30,
                             json={"expiresIn": seconds})).json()
        return f"{self.url}/storage/v1{r.get('signedURL') or r.get('signedUrl')}"

    def delete(self, names):
        if names:
            ok(requests.delete(f"{self.url}/storage/v1/object/{self.bucket}", headers=self.h(), timeout=30,
                               json={"prefixes": list(names)}))

    def listing(self):
        return ok(requests.post(f"{self.url}/storage/v1/object/list/{self.bucket}", headers=self.h(), timeout=30,
                                json={"prefix": "", "limit": 1000})).json()


STORE = Store()


class Tokens:
    """Rotating OAuth tokens in the private Supabase table app_tokens (row security on, no policies, no anon/
    authenticated privileges): only the service key can read or write them."""

    def available(self):
        return STORE.available()

    def get(self, name):
        rows = ok(requests.get(f"{STORE.url}/rest/v1/app_tokens", headers=STORE.h(), timeout=30,
                               params={"name": f"eq.{name}", "select": "value,updated_at"})).json()
        return rows[0] if rows else None

    def set(self, name, value):
        ok(requests.post(f"{STORE.url}/rest/v1/app_tokens", timeout=30, json={
            "name": name, "value": value, "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())},
            headers=STORE.h(**{"Prefer": "resolution=merge-duplicates,return=minimal", "Content-Type": "application/json"})))

    def delete(self, name):
        ok(requests.delete(f"{STORE.url}/rest/v1/app_tokens", headers=STORE.h(), timeout=30, params={"name": f"eq.{name}"}))


TOKENS = Tokens()


def stash(path, key):
    """Keep the finished clip privately. Returns a storage reference (never a URL), or None without Supabase."""
    return STORE.put(path, key) if STORE.available() else None


def drop(key):
    if not STORE.available():
        return
    try:
        STORE.delete([f"{key}.mp4"])
    except Exception as e:
        print(f"Clip store cleanup failed for {key}: {scrub(e)}")


def prune(s, max_days=RETENTION_DAYS):
    """Delete stored clips nobody needs any more: not pending, not waiting to publish, or older than max_days."""
    if not STORE.available():
        return 0
    keep = set(s.get("pending", {})) | {k for k, j in s.get("publish", {}).items() if not j.get("finished")}
    old = []
    for f in STORE.listing():
        key = f["name"].removesuffix(".mp4")
        made = time.mktime(time.strptime(f.get("created_at", "")[:19], "%Y-%m-%dT%H:%M:%S")) - time.timezone
        age = time.time() - made
        if (key not in keep and age > 3 * 3600) or age > max_days * 86400:  # 3 h grace: another run may own it
            old.append(f["name"])
    STORE.delete(old)
    return len(old)


def fetch(item, dst, tg_file=None):
    """Get the finished clip back: private store first, then the bot's Telegram copy."""
    if item.get("file_ref") and STORE.available():
        try:
            return STORE.get(item["file_ref"], dst)
        except Exception as e:
            print(f"Private store read failed ({scrub(e)[:200]}); trying Telegram's copy")
    if item.get("tg_file_id") and tg_file:
        return tg_file(item["tg_file_id"], dst)
    raise RuntimeError("finished clip not found (private store and Telegram copy both unavailable)")


# ---------- queue ----------

def mode():
    """PUBLISH_MODE repo variable. "test" (default): YouTube uploads private, TikTok SELF_ONLY, Instagram and X are
    not posted at all (they have no private posts). "live": public posting. Only the owner switches it."""
    return "live" if (ENV("PUBLISH_MODE") or "").strip().lower() == "live" else "test"


PRIVATE_OK = ("youtube", "tiktok")  # platforms that can take a private test post


def platforms_for(campaign):
    """Only the platforms the campaign explicitly lists. No list = nowhere (never "everything connected")."""
    return list(dict.fromkeys(PLATFORMS[p] for p in campaign.get("platforms", []) if p in PLATFORMS))


def job_platforms(job, campaign):
    """What an approval covers: the platforms shown on the clip when it was approved, and still allowed by the
    campaign now. Clips sent before this snapshot existed fall back to the campaign's list."""
    allowed = platforms_for(campaign)
    shown = job.get("platforms")
    return [p for p in allowed if p in shown] if shown is not None else allowed


def distribution(campaign):
    """The 'Approve = publish to' block shown on every clip, one yes/no line per platform."""
    allowed = platforms_for(campaign)
    lines = ["Approve = publish to:"] + [f"{'✅' if p in allowed else '—'} {NAMES[p]}: {'yes' if p in allowed else 'no'}"
                                         for p in NAMES]
    odd = [p for p in campaign.get("platforms", []) if p not in PLATFORMS]
    if odd:
        lines.append(f"⚠️ Not supported, won't be posted: {', '.join(odd)}")
    if not allowed:
        lines.append("⚠️ This campaign lists no platforms: approving publishes nowhere.")
    if mode() == "test":
        lines.append("🧪 TEST MODE: YouTube/TikTok upload as private only; Instagram/X are not posted.")
    return allowed, "\n".join(lines)


PROCESSING_HOURS = 24  # a post still "processing" after this long is reported and given up
RUN_BUDGET = 20 * 60  # seconds of publishing per run, so the hourly job never hits its 50-minute timeout


def headline_of(caption, tags):
    """The post's own words: the caption without the campaign's tag line (an edited caption may have paragraphs)."""
    tail = " ".join(tags)
    return caption[:-len(tail)].rstrip() if tail and caption.endswith(tail) else caption.strip()


def run_queue(s, campaigns, notify, tg_file=None, save=lambda s: None):
    """Publish every approved clip to each of its campaign's platforms. Idempotent: a platform that was posted is
    never posted again (state is saved straight after each upload); failures retry on later runs up to MAX_TRIES,
    then are reported once."""
    by_name_c = {c["name"]: c for c in campaigns}
    queue = s.setdefault("publish", {})
    started = time.time()
    now = lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())  # noqa: E731
    for key, job in list(queue.items()):
        campaign = by_name_c.get(job["campaign"], {"name": job["campaign"]})
        posts = job.setdefault("posts", {})
        if job.get("finished") and not any(p.get("status") == "processing" for p in posts.values()):
            continue
        if not (job.get("file_ref") or job.get("tg_file_id")) and not posts:
            job.update(finished=True, posts={p: {"status": "manual"} for p in job_platforms(job, campaign)})
            notify(job, "This clip was made before auto-publishing existed, so its file wasn't kept: post this one "
                        "by hand from Telegram. Clips sent from now on publish themselves.")
            save(s)
            continue
        # not_connected is final for this clip: the owner was told to post it by hand, so connecting a platform
        # later must not post it a second time.
        todo = [p for p in job_platforms(job, campaign) if posts.get(p, {}).get("status") not in ("posted", "gave_up", "not_connected", "held_test")]
        report, video = [], None
        for p in todo:
            post = posts.setdefault(p, {"status": "queued", "tries": 0})
            try:
                if post["status"] == "processing":
                    age = time.time() - time.mktime(time.strptime(post.get("at", now()), "%Y-%m-%dT%H:%M:%SZ")) + time.timezone
                    b = by_name(post.get("backend"))
                    if b:
                        post.update(b.resolve(p, post))
                    if post["status"] == "posted":
                        report.append(f"✅ {NAMES[p]}: {post.get('url') or 'posted (link pending)'}")
                    elif age > PROCESSING_HOURS * 3600:
                        raise Rejected(f"still not live after {PROCESSING_HOURS} h; check the account")
                    continue
                if time.time() - started > RUN_BUDGET:
                    continue  # next run carries on
                if mode() == "test" and p not in PRIVATE_OK:
                    post["status"] = "held_test"  # final for this clip: approval was given in test mode
                    report.append(f"🧪 {NAMES[p]}: test mode, not posted (no private posts on {NAMES[p]})")
                    continue
                post["tries"] = post.get("tries", 0) + 1  # every attempt counts, including a failed connection check
                b = backend_for(p)  # a Postiz outage raises here and counts as a failed try, not "not connected"
                if not b:
                    post["status"] = "not_connected"
                    report.append(f"⏸ {NAMES[p]}: not connected yet, post it by hand for now")
                    continue
                if video is None:
                    WORK.mkdir(exist_ok=True)
                    video = fetch(job, WORK / f"{key}_pub.mp4", tg_file)
                tags = campaign.get("tags", [])
                headline = headline_of(job["caption"], tags)
                test = mode() == "test"
                meta = {"title": youtube_title(headline.splitlines()[0], tags), "tags": tags, "test": test,
                        "visibility": "private" if test else campaign.get("visibility", "public")}
                if p == "instagram" and b is DIRECT["instagram"] and job.get("file_ref") and STORE.available():
                    meta["signed_url"] = STORE.signed_url(job["file_ref"])  # expires in an hour
                post.update(b.publish(p, str(video), post_text(p, headline, tags), meta), backend=b.name, at=now(), error=None)
                save(s)  # recorded before anything else can fail: a crash now can't cause a second post
                note = f" ⚠️ {post['warning']}" if post.get("warning") else ""
                report.append(f"{'✅' if post['status'] == 'posted' else '⏳'} {NAMES[p]} via {b.name}: "
                              f"{post.get('url') or 'uploading, link on the next run'}{note}")
            except Exception as e:
                post["error"] = scrub(e)[:300]
                if post["status"] == "processing":
                    if isinstance(e, Rejected):  # the platform refused it after upload, or it never went live
                        post["status"] = "gave_up"
                        report.append(f"❌ {NAMES[p]}: {post['error']}")
                    else:  # network trouble while asking: it may well be live, ask again next run
                        print(f"Status check {key} {p} failed: {post['error']}")
                elif post.get("tries", 0) >= MAX_TRIES:
                    post["status"] = "gave_up"
                    report.append(f"❌ {NAMES[p]}: gave up after {MAX_TRIES} tries: {post['error']}")
                else:
                    print(f"Publish {key} {p} failed (try {post['tries']}): {post['error']}")
            save(s)
        if report:
            notify(job, "\n".join(report))
        if all(posts.get(p, {}).get("status") in ("posted", "gave_up", "not_connected", "held_test") for p in job_platforms(job, campaign)):
            if not job.get("finished"):
                drop(key)  # every platform is done: the stored file is no longer needed
            job["finished"] = True
        if key in s.get("clips", {}):  # performance ledger
            s["clips"][key]["posts"] = {p: {k: v for k, v in post.items() if k in ("url", "id", "status", "backend", "at", "privacy")}
                                        for p, post in posts.items()}
        save(s)
    return queue


# ---------- analytics ----------

STATS_EVERY = 6 * 3600
STATS_DAYS = 30
KEEP_JOBS_DAYS = 45  # finished publish records are dropped after this (the clips ledger keeps the summary)


def age_days(stamp):
    if not stamp:
        return 1e9
    return (time.time() - time.mktime(time.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ")) + time.timezone) / 86400


def forget_old(s):
    for key in [k for k, j in s.get("publish", {}).items() if j.get("finished") and age_days(j.get("approved_at")) > KEEP_JOBS_DAYS]:
        del s["publish"][key]


def refresh_stats(s, campaigns):
    """Every 6 hours: read views/likes/comments for each published post into the ledger, and estimate earnings
    from the campaign's CPM (estimate only: the campaign's approved views and Whop payouts are the real figures)."""
    if time.time() - s.get("stats_at", 0) < STATS_EVERY:
        return 0
    s["stats_at"] = time.time()
    by_c, n = {c["name"]: c for c in campaigns}, 0
    for key, job in s.get("publish", {}).items():
        for p, post in job.get("posts", {}).items():
            if post.get("status") != "posted" or not post.get("id") or age_days(post.get("at")) > STATS_DAYS:
                continue  # campaigns count views in the first weeks; older reads only cost quota (and money on X)
            b = by_name(post.get("backend"))
            if not b or b is POSTIZ:
                continue  # Postiz's public API has no per-post statistics (checked 2026-12-09)
            if p == "x" and age_days(post.get("stats_at_x")) < 1:
                continue  # X charges ~$0.005 per read: once a day is enough
            if p == "x":
                post["stats_at_x"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            try:
                st = b.stats(p, post)
            except Exception as e:
                print(f"Stats {key} {p}: {scrub(e)[:200]}")
                continue
            clip = s.setdefault("clips", {}).setdefault(key, {"campaign": job["campaign"], "views": {}})
            clip.setdefault("views", {})[p] = {**st, "at": time.strftime("%Y-%m-%d")}
            n += 1
        clip = s.get("clips", {}).get(key)
        if clip:
            clip["earnings_est_usd"] = estimate(by_c.get(job["campaign"], {}), clip.get("views", {}))
    return n


def estimate(campaign, views):
    pay = campaign.get("payment", {})
    if pay.get("type") != "cpm":
        return None  # pool campaigns: share depends on everyone's views; only Whop knows
    total = 0.0
    for v in views.values():
        n = v.get("views") or 0
        if n >= pay.get("min_views_per_video", 0):
            total += min(n / 1000 * pay.get("usd_per_1k", 0), pay.get("max_payout_per_clip_usd") or 1e9)
    return round(total, 2)
