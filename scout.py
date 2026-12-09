"""Campaign finder: read Content Rewards' public clipping campaigns, rank them, send the best to Telegram.

Ranked by money still in the budget per clipper already in it (a big pool with few clippers = biggest share),
showing the pay rate. Run daily by .github/workflows/scout.yml.
"""
import re

import requests

from clipper import CHAT, tg

LIST = "https://contentrewards.com/c/discover/clipping"
READER = "https://r.jina.ai/"  # renders the page to text; the list is built in the browser
CARD = re.compile(r"\[ ?(?P<org>[^\]·]+)·(?P<age>\w+) (?P<title>[^\]]+?) \$(?P<spent>[\d.,]+[KM]?)/\$(?P<budget>[\d.,]+[KM]?)"
                  r"(?P<clippers>\d+)\W*(?P<rate>\$[^\]]*?)/1K\]\((?P<url>https://contentrewards\.com/c/campaigns/[^)]+)\)")


def money(text):
    n = float(text.replace(",", "").rstrip("KM"))
    return n * {"K": 1e3, "M": 1e6}.get(text[-1], 1)


def campaigns(page):
    seen, out = set(), []
    for m in CARD.finditer(page):
        if m["url"] in seen:
            continue
        seen.add(m["url"])
        left = money(m["budget"]) - money(m["spent"])
        clippers = int(m["clippers"])
        out.append({"org": m["org"].strip(), "title": m["title"].strip(), "url": m["url"], "left": left,
                    "budget": money(m["budget"]), "clippers": clippers, "rate": m["rate"].replace("⁩", ""),
                    "per_clipper": left / (clippers + 1)})
    for c in out:
        c.update(opportunity(c))
    return sorted(out, key=lambda c: -c["score"])


# What our pipeline can actually produce from GitHub today (Twitch, campaign files) vs. what it can't (YouTube-only
# sources, faces on camera, app demos). Words are matched in the campaign title.
FITS = {"stream": 15, "twitch": 15, "kick": 8, "gaming": 12, "fortnite": 12, "podcast": 10, "clip": 8, "highlights": 8}
MISFITS = {"ugc": -40, "app": -25, "logo": -30, "sound": -30, "music": -20, "song": -20, "repost": -40,
           "slideshow": -30, "faceless": 0, "voiceover": -15}


def rate_usd(rate):
    m = re.search(r"\$([\d.]+)", rate or "")
    return float(m[1]) if m else 0.0


def opportunity(c):
    """0-100: money (rate, budget left per clipper) + fit with what the engine can make. Evidence, not prediction."""
    rate, words = rate_usd(c["rate"]), re.findall(r"[a-z]+", c["title"].lower())
    money_pts = min(40, rate * 20) + min(30, c["per_clipper"] / 50)  # $2/1K = 40; $1,500 left per clipper = 30
    fit = sum(v for k, v in FITS.items() if k in words) + sum(v for k, v in MISFITS.items() if k in words)
    score = max(0, min(100, round(money_pts + 15 + max(-60, min(30, fit)))))
    why = [f"${rate:g}/1K", f"${c['per_clipper']:,.0f} left per clipper"]
    why += [f"fits ({', '.join(k for k in FITS if k in words)})"] if any(k in words for k in FITS) else []
    why += [f"poor fit ({', '.join(k for k in MISFITS if k in words and MISFITS[k])})"] if any(
        k in words and MISFITS[k] for k in MISFITS) else []
    return {"score": score, "why": "; ".join(why)}


def main():
    r = requests.get(READER + LIST, timeout=90)
    r.raise_for_status()
    page = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", r.text)  # images sit inside each campaign's link text
    best = [c for c in campaigns(page) if c["left"] >= 300][:10]
    if not best:
        print("No campaigns parsed: the page layout may have changed")
        return
    lines = ["🔎 Best open clipping campaigns (opportunity score: pay + money left per clipper + fit with what "
             "the bot can make):", ""]
    for i, c in enumerate(best, 1):
        lines.append(f"{i}. {c['title']} ({c['org']}) · score {c['score']}\n   {c['rate']}/1K · ${c['left']:,.0f} left · "
                     f"{c['clippers']} clippers\n   {c['why']}\n   {c['url']}")
    lines.append("\nWant one? Tell Claude which, and it sets up the rules + sources.")
    tg("sendMessage", data={"chat_id": CHAT, "text": "\n".join(lines)[:4096], "disable_web_page_preview": "true"})
    print(f"Sent {len(best)} campaigns")


if __name__ == "__main__":
    main()
