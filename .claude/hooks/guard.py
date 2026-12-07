"""PreToolUse guard: block writing secrets into files and staging .env files. Exit 2 = block (message to Claude)."""
import json
import re
import sys

SECRET = re.compile(r"\b\d{8,10}:AA[A-Za-z0-9_-]{30,}\b"          # Telegram bot token
                    r"|\bgh[pousr]_[A-Za-z0-9]{30,}\b"            # GitHub token
                    r"|\bsk-ant-[A-Za-z0-9_-]{20,}\b"             # Anthropic key
                    r"|\bx-access-token:[A-Za-z0-9_]{20,}")       # literal token in a git URL

# Files that hold secrets: .env and .env.* (except templates), private keys, credential/secret JSON, SSH keys.
SECRET_FILE = re.compile(r"(^|[/\\\s'\"=])(\.env(\.(?!example\b|sample\b|template\b)[\w.-]+)?|[\w.-]*\.(pem|key|p12|pfx)"
                         r"|id_(rsa|ed25519|ecdsa)[\w.]*|[\w.-]*(credentials|secrets?|service[-_]account)[\w.-]*\.json)"
                         r"(?=$|[\s'\";|&)])", re.I)

data = json.load(sys.stdin)
tool, inp = data.get("tool_name", ""), data.get("tool_input", {})
if tool in ("Write", "Edit", "MultiEdit", "Read"):
    path = inp.get("file_path", "")
    text = inp.get("content", "") + inp.get("new_string", "") + "".join(e.get("new_string", "") for e in inp.get("edits", []))
    if SECRET_FILE.search(path):
        sys.exit(print(f"Blocked: {path} holds secrets; the owner edits it, not Claude.", file=sys.stderr) or 2)
    if SECRET.search(text):
        sys.exit(print("Blocked: this looks like a real secret. Use a GitHub secret / env var instead.", file=sys.stderr) or 2)
elif tool == "Bash":
    cmd = inp.get("command", "")
    if SECRET_FILE.search(cmd):  # cat/cp/git add/... of a secret file
        sys.exit(print("Blocked: the command touches a secret file (.env, key, credentials).", file=sys.stderr) or 2)
    if SECRET.search(cmd):
        sys.exit(print("Blocked: the command contains a secret-looking token.", file=sys.stderr) or 2)
sys.exit(0)
