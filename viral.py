"""Viral-moment engine: find, score and rank distinct clip candidates in a long source.

Pure functions, no I/O. Inputs: word timestamps (faster-whisper), per-second loudness, optional scene-change
times (ffmpeg scdet). Output: moments on sentence boundaries with a 0-100 score, per-criterion evidence, penalties,
confidence and basis.

basis = "rule-based": transparent heuristics, no AI, no performance data yet. It ranks candidates; it does not
predict virality. When real results exist, tune CATEGORIES weights from them (see docs/CONTENT_PIPELINE.md).
"""
import math
import re

# Content categories: scoring weights (sum 100), clip length range, default template.
CATEGORIES = {
    "gaming":        {"weights": {"hook": 15, "value": 10, "emotion": 20, "standalone": 10, "retention": 15, "share": 20, "campaign": 10},
                      "length": (15, 50), "layout": "auto"},
    "podcast":       {"weights": {"hook": 20, "value": 15, "emotion": 10, "standalone": 20, "retention": 15, "share": 10, "campaign": 10},
                      "length": (25, 75), "layout": "full"},
    "business":      {"weights": {"hook": 20, "value": 25, "emotion": 5, "standalone": 15, "retention": 15, "share": 10, "campaign": 10},
                      "length": (20, 60), "layout": "auto"},
    "comedy":        {"weights": {"hook": 15, "value": 10, "emotion": 20, "standalone": 15, "retention": 10, "share": 20, "campaign": 10},
                      "length": (15, 45), "layout": "full"},
    "entertainment": {"weights": {"hook": 20, "value": 10, "emotion": 20, "standalone": 10, "retention": 15, "share": 15, "campaign": 10},
                      "length": (15, 50), "layout": "auto"},
    "general":       {"weights": {"hook": 20, "value": 15, "emotion": 15, "standalone": 15, "retention": 15, "share": 10, "campaign": 10},
                      "length": (15, 60), "layout": "auto"},
}
CATEGORY_WORDS = [("gaming", r"gam|stream|esport|valorant|fortnite"), ("podcast", r"podcast|interview|debate|talk"),
                  ("business", r"business|entrepreneur|trad|financ|invest|money|education"),
                  ("comedy", r"comed|stand.?up|funny"), ("entertainment", r"entertain|lifestyle|vlog|reaction|challenge")]


def category(text):
    """Campaign `category` text -> a CATEGORIES key (first match wins; 'trading / lifestyle' -> business)."""
    return next((key for key, pat in CATEGORY_WORDS if re.search(pat, text or "", re.I)), "general")


FILLER_START = re.compile(r"^(and|but|so|or|because|which|that|it|he|she|they|this|um+|uh+|like|yeah|okay)\b", re.I)
STRONG = re.compile(r"\b(never|always|worst|best|crazy|insane|biggest|million|secret|truth|nobody|everyone|"
                    r"wrong|mistake|lost|won|broke|rich|quit|fired|scam|wild|literally|actually|honestly)\b", re.I)
STORY = re.compile(r"\b(when i was|one time|i remember|the day|true story|so i|we were|back in)\b", re.I)
LAUGH = re.compile(r"\b(ha(ha)+|lol|lmao|laugh)\b", re.I)
END = re.compile(r"[.!?]$")
BACK_REF = re.compile(r"\b(that|this|it|he|she|they|him|them|those|these)\b", re.I)


def sentences(words):
    """Group words into sentences on . ! ? (whisper punctuates); long run-ons are split at 2 s pauses."""
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        gap = words[i + 1]["start"] - w["end"] if i + 1 < len(words) else 0
        if END.search(w["word"].strip()) or gap > 2.0:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return [{"start": s[0]["start"], "end": s[-1]["end"], "words": s,
             "text": " ".join(w["word"].strip() for w in s).strip()} for s in out]


def _levels(loudness, a, b):
    return [h["value"] for h in loudness if a <= h["start_time"] < b]


def score_window(sents, loudness=(), keywords=(), base_level=None, scenes=(), cat="general", prev=None):
    """Score one candidate (a run of sentences) -> dict: score 0-100, parts, penalties, evidence, confidence, basis,
    reason, hook, category."""
    weights = CATEGORIES.get(cat, CATEGORIES["general"])["weights"]
    words = [w for s in sents for w in s["words"]]
    start, end = sents[0]["start"], sents[-1]["end"]
    dur = max(end - start, 1e-6)
    first, last = sents[0]["text"], sents[-1]["text"]
    text = " ".join(s["text"] for s in sents)
    gaps = [b["start"] - a["end"] for a, b in zip(words, words[1:])]
    pace = len(words) / dur
    p, ev = {}, {}

    # Speech: opening line, strong statements, stories, complete question -> answer exchanges.
    hook = 0.35 * (first[-1:] in "!?") + 0.35 * bool(STRONG.search(first)) + 0.3 * (3 <= len(first.split()) <= 14)
    p["hook"] = hook
    ev["hook"] = f"opens: {first[:50]!r}"
    qa = any(s["text"].endswith("?") for s in sents[:-1])
    story = bool(STORY.search(text))
    p["value"] = min(1.0, pace / 3.0) * 0.6 + 0.2 * qa + 0.2 * story
    ev["value"] = f"{pace:.1f} words/s" + (", question answered" if qa else "") + (", story" if story else "")

    # Audio: loudness above the source's norm, sudden energy jump, laughter/exclamations.
    levels = _levels(loudness, start, end)
    before = _levels(loudness, start - 10, start)
    if levels and base_level is not None:
        above = max(levels) - base_level
        jump = max(levels) - (sum(before) / len(before)) if before else 0
        p["emotion"] = min(1.0, max(0.0, above / 12) * 0.7 + max(0.0, jump / 10) * 0.3)
        ev["emotion"] = f"peak {above:+.0f} dB vs typical, jump {jump:+.0f} dB vs previous 10 s"
    else:
        p["emotion"] = min(1.0, text.count("!") / 3)
        ev["emotion"] = f"{text.count('!')} exclamations (no loudness data)"
    if LAUGH.search(text):
        p["emotion"] = max(p["emotion"], 0.7)
        ev["emotion"] += ", laughter"

    # Context: complete thought in, complete thought out.
    p["standalone"] = 0.5 * (not FILLER_START.search(first)) + 0.5 * bool(END.search(last))
    ev["standalone"] = ("starts clean" if not FILLER_START.search(first) else f"starts on {first.split()[0]!r}") + \
        (", ends on a full stop" if END.search(last) else ", ends mid-thought")

    # Retention: length sweet spot for the category, no dead air, visual change (gaming/entertainment).
    lo, hi = CATEGORIES.get(cat, CATEGORIES["general"])["length"]
    cuts = sum(start <= t < end for t in scenes)
    p["retention"] = (1.0 if lo <= dur <= hi else 0.6) * (1 - min(0.5, max(gaps, default=0) / 8))
    if scenes and cat in ("gaming", "entertainment"):
        p["retention"] = min(1.0, p["retention"] * 0.8 + min(1.0, cuts / max(1, dur / 10)) * 0.2)
    ev["retention"] = f"{dur:.0f}s (category sweet spot {lo}-{hi}s), longest pause {max(gaps, default=0):.1f}s" + \
        (f", {cuts} scene changes" if scenes else "")

    # Shareability: payoff at the end, strong words, a beat (pause) before the punchline.
    beat = len(sents) > 1 and 0.8 <= sents[-1]["start"] - sents[-2]["end"] <= 2.5
    p["share"] = min(1.0, 0.4 * (last[-1:] in "!?") + 0.2 * len(STRONG.findall(text)) + 0.3 * beat
                     + 0.4 * bool(LAUGH.search(text)))
    ev["share"] = ("ends on !/?" if last[-1:] in "!?" else "flat ending") + (", pause before the payoff" if beat else "")

    hits = [k for k in keywords if re.search(re.escape(k), text, re.I)]
    p["campaign"] = min(1.0, 0.5 + 0.25 * len(hits)) if keywords else 0.5
    ev["campaign"] = f"keywords: {', '.join(hits)}" if hits else ("no campaign keywords" if keywords else "no keywords set")

    parts = {k: round(max(0.0, min(1.0, v)) * weights[k], 1) for k, v in p.items()}

    # Penalties: spread mediocre from strong instead of letting everything land near the middle.
    pen = {}
    if hook < 0.35:
        pen["weak hook"] = 10
    if FILLER_START.search(first):
        pen["starts without context"] = 10
    if not END.search(last):
        pen["ends mid-thought"] = 8
    if prev and sents[0]["start"] - prev["end"] < 1.0 and BACK_REF.search(first):  # "...that?" refers to the line before
        pen["needs earlier setup"] = 12
    distinct = len({w["word"].strip(".,!?").lower() for w in words}) / max(1, len(words))
    if len(words) > 20 and distinct < 0.45:
        pen["repetitive"] = 8
    if max(gaps, default=0) > 3:
        pen["dead air"] = 5
    total = max(0, min(100, round(sum(parts.values()) - sum(pen.values()))))

    coverage = sum(w["end"] - w["start"] for w in words) / dur
    signals = 1 + bool(levels) + bool(scenes)
    conf = "high" if coverage > 0.5 and signals >= 2 else "medium" if coverage > 0.3 else "low"
    best = sorted(parts, key=lambda k: parts[k] / weights[k], reverse=True)[:2]
    reason = f"{cat}: strongest on {best[0]} and {best[1]}" + (f"; minus {', '.join(pen)}" if pen else "")
    return {"score": total, "parts": parts, "penalties": pen, "evidence": ev, "confidence": conf,
            "basis": "rule-based", "reason": reason, "hook": first, "category": cat}


def select_moments(words, loudness=(), n=5, min_len=15, max_len=60, min_score=0, keywords=(), scenes=(), cat="general"):
    """Whole-source scan: every sentence-aligned window of min_len..max_len seconds is a candidate; return the best
    `n` that don't overlap much (> 30% of the shorter one) and aren't near-repeats of a picked one."""
    sents = sentences(words)
    vals = sorted(h["value"] for h in loudness)
    base = vals[len(vals) // 2] if vals else None
    cands = []
    for i in range(len(sents)):
        for j in range(i, len(sents)):
            dur = sents[j]["end"] - sents[i]["start"]
            if dur > max_len:
                break
            if dur >= min_len:
                s = score_window(sents[i:j + 1], loudness, keywords, base, scenes, cat, sents[i - 1] if i else None)
                cands.append({"start": sents[i]["start"], "end": sents[j]["end"],
                              "text": " ".join(x["text"] for x in sents[i:j + 1]), **s})
    picked = []
    for c in sorted(cands, key=lambda c: (-c["score"], c["start"])):
        if c["score"] < min_score:
            break
        if all(overlap(c, p) <= 0.3 and similarity(c["text"], p["text"]) < 0.6 for p in picked):
            picked.append(c)
        if len(picked) == n:
            break
    return picked


def overlap(a, b):
    inter = max(0.0, min(a["end"], b["end"]) - max(a["start"], b["start"]))
    return inter / max(1e-6, min(a["end"] - a["start"], b["end"] - b["start"]))


def similarity(a, b):
    """Word-set overlap: catches the same story told twice in one source (a repeat, not a new clip)."""
    wa, wb = set(re.findall(r"[a-z']+", a.lower())), set(re.findall(r"[a-z']+", b.lower()))
    return len(wa & wb) / max(1, min(len(wa), len(wb)))


def pad(moment, total_seconds, before=0.4, after=0.6):
    """Seconds to cut, with a little air so the first word and the payoff aren't clipped."""
    return max(0, math.floor(moment["start"] - before)), min(total_seconds, math.ceil(moment["end"] + after))
