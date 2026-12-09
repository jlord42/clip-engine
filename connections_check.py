"""Check every publishing connection WITHOUT posting anything. Run by .github/workflows/connections-check.yml.

For each platform: are its secrets set, and does the account answer (prints the connected account's name)?
Also checks the private clip store and the private token table. Never prints keys or tokens.
X is only called when X_CHECK_PAID=1, because every X API call costs money (pay-per-use).
"""
import os
import sys

import publisher


def main():
    print(f"Publish mode: {publisher.mode()} (set repo variable PUBLISH_MODE=live only for an approved live test)")
    bad = 0
    store = publisher.STORE
    if store.available():
        try:
            store.ensure_private()
            publisher.TOKENS.set("selfcheck", "ok")
            back = publisher.TOKENS.get("selfcheck")
            publisher.TOKENS.delete("selfcheck")
            print(f"PASS: private clip store (bucket private) and private token table ({'read back ok' if back else 'READ FAILED'})")
            bad += not back
        except Exception as e:
            print(f"FAIL: private store: {publisher.scrub(e)[:300]}")
            bad += 1
    else:
        print("FAIL: private store: SUPABASE_URL / SUPABASE_SERVICE_KEY not visible")
        bad += 1
    for p, b in publisher.DIRECT.items():
        name = publisher.NAMES[p]
        missing = [k for k in b.needs if not os.environ.get(k)]
        if missing:
            print(f"NOT CONNECTED: {name} (missing secrets: {', '.join(missing)})")
            continue
        if p == "x" and os.environ.get("X_CHECK_PAID") != "1":
            print(f"SKIPPED: {name} secrets present; account check costs ~$0.01, run with X_CHECK_PAID=1 once approved")
            continue
        try:
            print(f"PASS: {name} connected as {b.whoami()}")
        except Exception as e:
            print(f"FAIL: {name}: {publisher.scrub(e)[:300]}")
            bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
