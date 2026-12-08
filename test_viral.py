"""Run: python test_viral.py  (pure logic, no media, no network)."""
from viral import CATEGORIES, category, overlap, pad, score_window, select_moments, sentences, similarity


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
story2 = ["Honestly the worst advice I ever got was to quit my job.",
          "Why would anyone tell a broke twenty year old that?",
          "Because my mentor believed you only grow when there is no safety net.",
          "He was wrong and I lost everything in six months!"]
words = talk(*filler, *story, *filler, *story2, *filler)

# Categories from campaign text; weights always sum to 100.
assert category("gaming streamer") == "gaming" and category("trading / lifestyle") == "business"
assert category("Podcast interviews") == "podcast" and category("stand-up comedy") == "comedy"
assert category(None) == "general" and all(sum(c["weights"].values()) == 100 for c in CATEGORIES.values())

# Sentences follow punctuation and long pauses.
assert len(sentences(talk("one two three.", "four five!"))) == 2
assert len(sentences(talk("one two three", gap=0) + talk("four five", start=10))) == 2

# Whole-source scan: both stories found as separate, sentence-aligned moments; filler is not picked first.
ms = select_moments(words, n=5, min_len=12, max_len=45, cat="business")
starts = {s["start"] for s in sentences(words)}
ends = {s["end"] for s in sentences(words)}
assert all(m["start"] in starts and m["end"] in ends for m in ms), ms
hooks = {m["hook"][:20] for m in ms[:2]}
assert hooks == {"Nobody believes me b", "Honestly the worst a"}, hooks
assert overlap(ms[0], ms[1]) == 0
# Context: starting on "Why would anyone tell ... that?" drops the setup line before it -> penalised.
mid = [x for x in sentences(words) if x["text"].startswith("Why would anyone")][0]
before = [x for x in sentences(words) if x["text"].startswith("Honestly the worst")][0]
assert "needs earlier setup" in score_window([mid], prev=before)["penalties"]

# Score is transparent: parts follow the category weights, penalties are listed, evidence for each criterion.
s = score_window(sentences(talk(*story)), cat="business")
assert set(s["parts"]) == set(CATEGORIES["business"]["weights"]) and s["basis"] == "rule-based"
assert set(s["evidence"]) == set(s["parts"]) and s["confidence"] in ("low", "medium", "high")
assert abs(sum(s["parts"].values()) - sum(s["penalties"].values()) - s["score"]) <= 1

# Differentiation: filler now scores far below a real story (penalised for weak hook / no context).
f = score_window(sentences(talk(*filler[:4])), cat="business")
assert s["score"] - f["score"] >= 30, (s["score"], f["score"], f["penalties"])
assert "weak hook" in f["penalties"] and "starts without context" in f["penalties"]

# Repeats: the same story told twice in one source yields one clip, not two.
twice = talk(*filler, *story, *filler, *story, *filler)
picked = select_moments(twice, n=5, min_len=12, max_len=45)
assert sum(m["hook"].startswith("Nobody believes me") for m in picked) == 1, [m["hook"] for m in picked]
assert similarity(" ".join(story), " ".join(story)) == 1.0 and similarity(" ".join(story), " ".join(story2)) < 0.4

# Audio: an energy jump raises emotion; a quiet copy of the same words scores lower.
quiet = talk(*story)
loud = [{"start_time": i, "end_time": i + 1, "value": -30.0} for i in range(40)]
hot = [dict(h, value=-8.0) if h["start_time"] >= 3 else h for h in loud]
calm = score_window(sentences(quiet), loud, base_level=-30.0)
excited = score_window(sentences(quiet), hot, base_level=-30.0)
assert excited["parts"]["emotion"] > calm["parts"]["emotion"] and "jump" in excited["evidence"]["emotion"]

# Visual: scene changes count for gaming retention, not for podcasts.
g0 = score_window(sentences(talk(*story)), cat="gaming")["parts"]["retention"]
g1 = score_window(sentences(talk(*story)), cat="gaming", scenes=[1, 4, 8, 12, 16])["parts"]["retention"]
p0 = score_window(sentences(talk(*story)), cat="podcast")["parts"]["retention"]
p1 = score_window(sentences(talk(*story)), cat="podcast", scenes=[1, 4, 8, 12, 16])["parts"]["retention"]
assert g1 > g0 * 0.8 and p1 == p0

# Context: a complete question -> answer exchange is valued.
qa = score_window(sentences(talk("What is the one mistake every new trader makes?",
                                 "They risk everything on one trade and never use a stop loss.")))
assert "question answered" in qa["evidence"]["value"]

# Quality gate and padding.
assert select_moments(words, n=5, min_len=12, max_len=45, min_score=101) == []
assert pad({"start": 10.2, "end": 40.1}, 41) == (9, 41)

# Campaign keywords raise suitability.
assert score_window(sentences(talk(*story)), keywords=["stop loss"])["parts"]["campaign"] > \
    score_window(sentences(talk(*story)))["parts"]["campaign"]

print("viral tests passed")
