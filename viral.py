"""Viral-moment engine: find, score and rank distinct clip candidates in a long transcript.

Pure functions, no I/O. Input: word timestamps (faster-whisper) and per-second loudness. Output: moments with
start/end on sentence boundaries, a 0-100 score with a breakdown, a reason and a hook line.

The score is a transparent heuristic from measurable signals (opening line, loudness, punctuation, pacing,
completeness). It ranks candidates; it does not predict virality. Real performance data should tune WEIGHTS.
"""
import math
import re

WEIGHTS = {"hook": 20, "value": 15, "emotion": 15, "standalone": 15, "retention": 15, "share": 10, "campaign": 10}
FILLER_START = re.compile(r"^(and|but|so|or|because|which|that|it|he|she|they|this|um+|uh+|like|yeah|okay)\b", re.I)
STRONG = re.compile(r"\b(never|always|worst|best|crazy|insane|biggest|million|secret|truth|nobody|everyone|"
                    r"wrong|mistake|lost|won|broke|rich|quit|fired|scam|wild|literally|actually)\b", re.I)
LAUGH = re.compile(r"\b(ha(ha)+|lol|lmao|laugh)\b", re.I)
END = re.compile(r"[.!?]$")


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


def _loud(loudness, a, b):
    vals = [h["value"] for h in loudness if a <= h["start_time"] < b]
    return max(vals) if vals else None


def score_window(sents, loudness=(), keywords=(), base_level=None):
    """Score one candidate (a run of sentences). Returns (total 0-100, parts, reason, hook)."""
    words = [w for s in sents for w in s["words"]]
    start, end = sents[0]["start"], sents[-1]["end"]
    dur = max(end - start, 1e-6)
    first, last = sents[0]["text"], sents[-1]["text"]
    text = " ".join(s["text"] for s in sents)
    gaps = [b["start"] - a["end"] for a, b in zip(words, words[1:])]
    pace = len(words) / dur  # words per second; lively speech ~2.5-3.5
    p = {}
    hook = 0.4 * bool(first[-1:] in "!?") + 0.3 * bool(STRONG.search(first)) + 0.3 * (3 <= len(first.split()) <= 14)
    p["hook"] = hook - 0.3 * bool(FILLER_START.search(first))
    p["value"] = min(1.0, pace / 3.0) * (1 - min(0.5, sum(g for g in gaps if g > 1.5) / dur))
    level = _loud(loudness, start, end)
    if level is not None and base_level is not None:
        p["emotion"] = max(0.0, min(1.0, (level - base_level) / 12))  # dB above the source's typical level
    else:
        p["emotion"] = min(1.0, text.count("!") / 3)
    p["emotion"] = max(p["emotion"], min(1.0, 0.5 * len(LAUGH.findall(text))))
    p["standalone"] = 0.5 * (not FILLER_START.search(first)) + 0.5 * bool(END.search(last))
    p["retention"] = (1.0 if 20 <= dur <= 45 else 0.7 if 12 <= dur <= 60 else 0.3) * (1 - min(0.5, max(gaps, default=0) / 8))
    p["share"] = min(1.0, 0.5 * bool(last[-1:] in "!?") + 0.25 * len(STRONG.findall(text)) + 0.5 * bool(LAUGH.search(text)))
    p["campaign"] = min(1.0, 0.5 + 0.25 * sum(bool(re.search(re.escape(k), text, re.I)) for k in keywords)) \
        if keywords else 0.5
    parts = {k: round(max(0.0, min(1.0, v)) * WEIGHTS[k], 1) for k, v in p.items()}
    total = round(sum(parts.values()))
    best = sorted(parts, key=lambda k: parts[k] / WEIGHTS[k], reverse=True)[:2]
    reason = f"strongest on {best[0]} and {best[1]}; {dur:.0f}s, {len(sents)} sentences"
    return total, parts, reason, first


def select_moments(words, loudness=(), n=5, min_len=15, max_len=60, min_score=0, keywords=()):
    """Every sentence-aligned window of min_len..max_len seconds is a candidate; return the best `n` that don't
    overlap much (> 30% of the shorter one), highest score first."""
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
                total, parts, reason, hook = score_window(sents[i:j + 1], loudness, keywords, base)
                cands.append({"start": sents[i]["start"], "end": sents[j]["end"], "score": total, "parts": parts,
                              "reason": reason, "hook": hook})
    picked = []
    for c in sorted(cands, key=lambda c: (-c["score"], c["start"])):
        if c["score"] < min_score:
            break
        if all(overlap(c, p) <= 0.3 for p in picked):
            picked.append(c)
        if len(picked) == n:
            break
    return picked


def overlap(a, b):
    inter = max(0.0, min(a["end"], b["end"]) - max(a["start"], b["start"]))
    return inter / max(1e-6, min(a["end"] - a["start"], b["end"] - b["start"]))


def pad(moment, total_seconds, before=0.4, after=0.6):
    """Seconds to cut, with a little air so the first word and the payoff aren't clipped."""
    return max(0, math.floor(moment["start"] - before)), min(total_seconds, math.ceil(moment["end"] + after))
