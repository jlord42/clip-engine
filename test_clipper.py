"""Run: python test_clipper.py  (needs ffmpeg; no network)."""
import pathlib
import subprocess
import tempfile

from clipper import ass_time, build_ass, peak_windows, render, twitch_seconds

assert ass_time(0) == "0:00:00.00"
assert ass_time(65.5) == "0:01:05.50"
assert ass_time(3725.25) == "1:02:05.25"

words = [{"word": w, "start": i * 0.5, "end": i * 0.5 + 0.4} for i, w in enumerate(" no {way} he did that".split())]
ass = build_ass(words)
lines = [l for l in ass.splitlines() if l.startswith("Dialogue")]
assert len(lines) == 2, lines
assert lines[0].endswith("NO (WAY) HE"), lines[0]
assert lines[0].split(",")[1:3] == ["0:00:00.00", "0:00:01.40"]

with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d)
    src, sub, dst = d / "in.mp4", d / "c.ass", d / "out.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=1280x720:duration=3",
                    "-f", "lavfi", "-i", "sine=duration=3", "-shortest", str(src)], check=True)
    sub.write_text(ass)
    render(src, sub, dst)
    size = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height",
                           "-of", "csv=p=0", str(dst)], capture_output=True, text=True, check=True).stdout.strip()
    assert size == "1080,1920", size

hm = [{"start_time": i * 10, "end_time": i * 10 + 10, "value": v} for i, v in enumerate([0.1, 0.9, 0.85, 0.2, 0.3, 1.0, 0.1])]
w = peak_windows(hm, n=3, length=30)
assert w[0] == (40, 70), w            # top peak (50-60s) centred in a 30s window
assert all(abs(a - b) >= 30 for (a, _), (b, _) in zip(w, w[1:])), w  # no overlaps
assert peak_windows([], 3, 30) == []

assert twitch_seconds("3h2m1s") == 10921 and twitch_seconds("45s") == 45

print("all tests passed")
