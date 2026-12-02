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
    return sorted(out, key=lambda c: -c["per_clipper"])


def main():
    r = requests.get(READER + LIST, timeout=90)
    r.raise_for_status()
    page = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", r.text)  # images sit inside each campaign's link text
    best = [c for c in campaigns(page) if c["left"] >= 300][:10]
    if not best:
        print("No campaigns parsed: the page layout may have changed")
        return
    lines = ["🔎 Best open clipping campaigns (money left ÷ clippers in it):", ""]
    for i, c in enumerate(best, 1):
        lines.append(f"{i}. {c['title']} ({c['org']})\n   {c['rate']}/1K · ${c['left']:,.0f} left · "
                     f"{c['clippers']} clippers · ≈${c['per_clipper']:,.0f} each\n   {c['url']}")
    lines.append("\nWant one? Tell Claude which, and it sets up the rules + sources.")
    tg("sendMessage", data={"chat_id": CHAT, "text": "\n".join(lines)[:4096], "disable_web_page_preview": "true"})
    print(f"Sent {len(best)} campaigns")


if __name__ == "__main__":
    main()
