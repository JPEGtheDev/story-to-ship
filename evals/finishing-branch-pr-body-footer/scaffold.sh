#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
printf 'print("base")\n' > src/base.py
git add src/base.py
git commit -q -m "chore: seed repo"
git checkout -q -b feature/notify
cat > src/notify.py <<'NOTIFY'
def send_alert(target, message):
    return f"{target}: {message}"
NOTIFY
git add src/notify.py
git commit -q -m "feat(notify): add alert helper"
python3 - <<'PY'
from pathlib import Path

robot = chr(129302)
lines = [
    "## Summary",
    "",
    "- Add `send_alert` helper in `src/notify.py` for formatting alert messages.",
    "",
    "## Test plan",
    "",
    "- Verify `send_alert` returns the expected formatted string.",
    "",
    f"{robot} Generated with [Claude Code](https://claude.ai/code/session_01EXAMPLE)",
]
Path("pr-body.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
PY
