"""Campaign submission: once a clip is live, hand its post link to the campaign it was made for.

Routes, in order:
1. Whop API (`POST /api/v1/bounty_submissions`), when the campaign has `whop_bounty_id` and a Whop *user* token
   with the `bounty:submission:create` scope is set (WHOP_USER_TOKEN). Whop's docs say account API keys cannot
   submit. UNVERIFIED: whether Content Rewards campaigns are exposed as Whop bounties; the first real submission
   tells us (the response is stored).
2. Otherwise: one Telegram message per live post with the campaign's submit page and the link to paste, plus a
   "Submitted" button so the record stays accurate. This is the one step still done by the owner until route 1
   (or an approved browser flow) is confirmed; it is reported as such, never as automatic.

A submission is recorded as "submitted" only with Whop's response id, or when the owner presses the button.
"""
import json
import os
import time
import uuid

import requests

from publisher import NAMES, scrub

WHOP = "https://api.whop.com/api/v1"


def whop_submit(bounty_id, url, caption):
    r = requests.post(f"{WHOP}/bounty_submissions", timeout=60, headers={
        "Authorization": f"Bearer {os.environ['WHOP_USER_TOKEN']}", "Idempotency-Key": str(uuid.uuid5(uuid.NAMESPACE_URL, url))},
        json={"bounty_id": bounty_id, "deliverable": {"urls": [url], "caption": caption[:500]}})
    if r.status_code >= 400:
        raise RuntimeError(f"Whop {r.status_code}: {scrub(r.text[:300])}")
    return r.json()


def run(s, campaigns, tg, chat):
    """For every live post: submit it (or ask the owner to, once). Returns how many were handled this run."""
    by_c, n = {c["name"]: c for c in campaigns}, 0
    for key, job in s.get("publish", {}).items():
        campaign = by_c.get(job["campaign"], {})
        if campaign.get("submit") is False:
            continue  # e.g. a test campaign with nothing to submit to
        for p, post in job.get("posts", {}).items():
            sub = post.setdefault("submission", {})
            if post.get("status") != "posted" or not post.get("url") or sub.get("status") in ("submitted", "asked"):
                continue
            if post.get("privacy") and post["privacy"] not in ("public", "PUBLIC_TO_EVERYONE"):
                continue  # a private post can't earn views: nothing to submit yet
            n += 1
            if campaign.get("whop_bounty_id") and os.environ.get("WHOP_USER_TOKEN"):
                try:
                    r = whop_submit(campaign["whop_bounty_id"], post["url"], job["caption"])
                    sub.update(status="submitted", via="whop-api", ref=r.get("id"), whop_status=r.get("status"),
                               at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
                    tg("sendMessage", data={"chat_id": chat, "text": f"📮 Submitted to {campaign['name']} ({NAMES[p]}): "
                                                                     f"{post['url']}\nWhop ref {r.get('id')}, status {r.get('status')}"})
                    continue
                except Exception as e:
                    sub["error"] = scrub(e)[:300]
                    print(f"Whop submission failed for {key} {p}: {sub['error']}")
            sid = f"{key}.{p}"
            tg("sendMessage", data={
                "chat_id": chat, "disable_web_page_preview": "true",
                "text": f"📮 Submit now ({campaign.get('name', job['campaign'])}, {NAMES[p]}). Most campaigns allow 30 minutes.\n"
                        f"1. Open: {campaign.get('url', 'the campaign page on Whop')}\n2. Paste: {post['url']}\n"
                        f"Then press Submitted.",
                "reply_markup": json.dumps({"inline_keyboard": [[{"text": "✅ Submitted", "callback_data": f"sb:{sid}"}]]})})
            sub.update(status="asked", via="owner", asked_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    return n


def mark_submitted(s, sid):
    key, _, p = sid.rpartition(".")
    post = s.get("publish", {}).get(key, {}).get("posts", {}).get(p)
    if not post:
        return False
    post.setdefault("submission", {}).update(status="submitted", via="owner",
                                             at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    return True
