"""PostToolUse: syntax-check an edited Python file, and validate edited JSON. Reports problems; never blocks."""
import json
import py_compile
import sys

path = json.load(sys.stdin).get("tool_input", {}).get("file_path", "")
try:
    if path.endswith(".py"):
        py_compile.compile(path, doraise=True)
    elif path.endswith(".json"):
        json.load(open(path))
except Exception as e:  # exit 2 shows the message to Claude so it fixes it now
    print(f"{path}: {e}", file=sys.stderr)
    sys.exit(2)
