"""Owner-triggered private upload test (workflow "publish-test"). Never public, whatever PUBLISH_MODE says.

YouTube: uploads a 5-second test video as PRIVATE and sends the link to Telegram.
TikTok: uploads as SELF_ONLY (private) when connected.
Instagram and X: no private posts exist, so only the sign-in is checked (the account name goes to Telegram).
Touches no campaign, no state.json and no approval queue.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

import publisher
from clipper import CHAT, tg


def main():
    os.environ["PUBLISH_MODE"] = "test"  # belt and braces: this script can never post publicly
    lines, bad = ["🧪 Private publishing test (nothing public)"], 0
    with tempfile.TemporaryDirectory() as d:
        clip = pathlib.Path(d) / "test.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=1080x1920:duration=5:rate=30",
                        "-f", "lavfi", "-i", "sine=frequency=440:duration=5", "-shortest", "-pix_fmt", "yuv420p",
                        "-c:v", "libx264", "-c:a", "aac", str(clip)], check=True)
        meta = {"title": "ClippingCartelHQ private test #Shorts", "tags": [], "test": True, "visibility": "private"}
        for p, b in publisher.DIRECT.items():
            name = publisher.NAMES[p]
            if not b.available():
                lines.append(f"⏸ {name}: not connected")
                continue
            try:
                who = b.whoami() if p != "x" else "(X sign-in check skipped: it costs money)"
                if p in publisher.PRIVATE_OK:
                    post = b.publish(p, str(clip), "ClippingCartelHQ private test. Safe to delete.", meta)
                    if p == "youtube" and post.get("privacy") != "private":
                        raise RuntimeError(f"YouTube reports privacy {post.get('privacy')!r}, expected private")
                    lines.append(f"✅ {name} ({who}): private test upload {post.get('url') or post.get('id')} "
                                 f"[{post.get('privacy') or 'private'}]")
                else:
                    lines.append(f"✅ {name}: signed in as {who}. No upload: {name} has no private posts.")
            except Exception as e:
                bad += 1
                lines.append(f"❌ {name}: {publisher.scrub(e)[:300]}")
    text = "\n".join(lines)
    print(text)
    tg("sendMessage", data={"chat_id": CHAT, "text": text, "disable_web_page_preview": "true"})
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
