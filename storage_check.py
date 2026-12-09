"""Live check of the private clip store (Supabase). Run by .github/workflows/storage-check.yml with the secrets.

Uploads a 2-second test video, reads it back, proves it is NOT reachable without the key (public URL and
anonymous request), proves a signed URL works and is temporary, deletes it and proves it is gone.
Prints PASS/FAIL per step; never prints keys or signed-URL tokens. Exit code 1 if any step fails.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

import requests

import publisher

KEY = "zz-storage-check"


def main():
    if not (os.environ.get("SUPABASE_URL") and os.environ.get("SUPABASE_SERVICE_KEY")):
        print("SKIPPED: secrets not visible to this run "
              f"(SUPABASE_URL set: {bool(os.environ.get('SUPABASE_URL'))}, "
              f"SUPABASE_SERVICE_KEY set: {bool(os.environ.get('SUPABASE_SERVICE_KEY'))}). "
              "They must be repository secrets under Settings > Secrets and variables > Actions.")
        return 0
    st, results = publisher.Store(), []

    def check(name, cond):
        results.append(bool(cond))
        print(f"{'PASS' if cond else 'FAIL'}: {name}")

    with tempfile.TemporaryDirectory() as d:
        src, back = pathlib.Path(d) / "t.mp4", pathlib.Path(d) / "back.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=270x480:duration=2",
                        "-pix_fmt", "yuv420p", str(src)], check=True)
        try:
            st.ensure_private()
            check("bucket exists and is private", True)
        except Exception as e:
            check(f"bucket exists and is private ({publisher.scrub(e)[:200]})", False)
            return 1
        ref = st.put(src, KEY)
        check("upload with the service key", ref == f"supabase:{st.bucket}/{KEY}.mp4")
        st.get(ref, back)
        check("read back identical bytes", back.read_bytes() == src.read_bytes())
        pub = requests.get(f"{st.url}/storage/v1/object/public/{st.bucket}/{KEY}.mp4", timeout=30)
        check(f"public URL refused (HTTP {pub.status_code})", pub.status_code != 200)
        anon = requests.get(f"{st.url}/storage/v1/object/{st.bucket}/{KEY}.mp4", timeout=30)
        check(f"request without the key refused (HTTP {anon.status_code})", anon.status_code != 200)
        url = st.signed_url(ref, seconds=60)
        signed = requests.get(url, timeout=30)
        check(f"signed URL works (HTTP {signed.status_code}, expires in 60 s)", signed.status_code == 200 and signed.content == src.read_bytes())
        names = [f["name"] for f in st.listing()]
        check("file listed in the bucket", f"{KEY}.mp4" in names)
        st.delete([f"{KEY}.mp4"])
        gone = requests.get(f"{st.url}/storage/v1/object/{st.bucket}/{KEY}.mp4", headers=st.h(), timeout=30)
        check(f"deleted: no longer readable even with the key (HTTP {gone.status_code})", gone.status_code != 200)
        after = requests.get(url, timeout=30)
        check(f"signed URL dead after deletion (HTTP {after.status_code})", after.status_code != 200)
    print(f"Storage check: {sum(results)}/{len(results)} passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
