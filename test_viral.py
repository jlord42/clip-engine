"""Run: python test_viral.py  (pure logic, no media, no network)."""
from viral import overlap, pad, score_window, select_moments, sentences


def talk(*lines, gap=0.3, start=0.0):
    """Fake whisper words: each line is a sentence, 0.35 s per word."""
    words, t = [], start
    for line in lines:
        for w in line.split():
            words.append({"word": " " + w, "start": t, "end": t + 0.3})
            t += 0.35
        t += gap
    return words


filler = ["and then we kind of went over there and looked at the stuff for a while."] * 6
story = ["Nobody believes me but I lost a million dollars in one trade!",
         "I was up all night watching the chart drop every single minute.",
         "My wife walked in and asked why I was crying at five in the morning.",
         "And that is the day I learned to always use a stop loss!"]
words = talk(*filler, *story, *filler, *story, *filler)

# Sentences follow punctuation and long pauses.
assert len(sentences(talk("one two three.", "four five!"))) == 2
assert len(sentences(talk("one two three", gap=0) + talk("four five", start=10))) == 2  # 2 s+ pause splits

# The two stories are found as two separate moments, each starting and ending on a sentence boundary.
ms = select_moments(words, n=5, min_len=12, max_len=45)
top = ms[:2]
starts = {s["start"] for s in sentences(words)}
ends = {s["end"] for s in sentences(words)}
assert all(m["start"] in starts and m["end"] in ends for m in ms), ms
assert all(m["hook"].startswith("Nobody believes me") for m in top), [m["hook"] for m in top]
assert overlap(top[0], top[1]) == 0, top  # distinct clips, not overlapping copies
assert all(m["score"] > ms[-1]["score"] for m in top) or len(ms) == 2

# Breakdown follows the weights and sums to the score; reasons are given.
t, parts, reason, hook = score_window(sentences(talk(*story)))
assert set(parts) == {"hook", "value", "emotion", "standalone", "retention", "share", "campaign"}
assert abs(sum(parts.values()) - t) <= 1 and 0 <= t <= 100 and "strongest on" in reason
filler_score = score_window(sentences(talk(*filler[:4])))[0]
assert t > filler_score + 15, (t, filler_score)

# Loudness: the louder of two otherwise identical windows ranks higher.
twin = talk(*story, *filler, *story)
loud = [{"start_time": i, "end_time": i + 1, "value": -30.0} for i in range(int(twin[-1]["end"]) + 2)]
second_story_at = sentences(twin)[-4]["start"]
for h in loud:
    if h["start_time"] >= second_story_at:
        h["value"] = -10.0
best = select_moments(twin, loud, n=1, min_len=12, max_len=45)[0]
assert best["start"] >= second_story_at - 0.01, (best, second_story_at)

# Quality gate and padding.
assert select_moments(words, n=5, min_len=12, max_len=45, min_score=101) == []
assert pad({"start": 10.2, "end": 40.1}, 41) == (9, 41)

# Campaign keywords raise suitability.
kw = score_window(sentences(talk(*story)), keywords=["stop loss"])[1]["campaign"]
assert kw > score_window(sentences(talk(*story)))[1]["campaign"]

print("viral tests passed")
