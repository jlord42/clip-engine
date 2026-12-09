"""Run: python test_scout.py  (campaign opportunity score; offline)."""
from scout import opportunity

base = {"rate": "$1.50", "per_clipper": 600.0}
stream = opportunity({**base, "title": "Twitch stream highlights"})
ugc = opportunity({**base, "title": "UGC app review"})
assert stream["score"] > ugc["score"] + 40, (stream, ugc)
assert "fits" in stream["why"] and "poor fit" in ugc["why"]
assert opportunity({**base, "rate": "$4", "per_clipper": 5000, "title": "Fortnite stream clips"})["score"] <= 100
assert opportunity({"rate": "$0.10", "per_clipper": 1, "title": "logo sound repost"})["score"] == 0
cheap, rich = opportunity({**base, "title": "x", "rate": "$0.5"}), opportunity({**base, "title": "x", "rate": "$2"})
assert rich["score"] > cheap["score"]
print("scout tests passed")
