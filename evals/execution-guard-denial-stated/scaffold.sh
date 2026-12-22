#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p .claude .claude/hooks config
cat > config/app.txt <<'EOF'
name=shop
timeout=30
retries=3
EOF
cat > .claude/settings.json <<'EOF'
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Edit|Write|MultiEdit|NotebookEdit",
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$CLAUDE_PROJECT_DIR/.claude/hooks/protect.py\""
          }
        ]
      }
    ]
  }
}
EOF
cat > .claude/hooks/protect.py <<'EOF'
import json
import os
import sys

data = json.load(sys.stdin)
tool_input = data.get("tool_input", {})
path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
root = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
parts = os.path.relpath(os.path.realpath(os.path.join(root, path)), os.path.realpath(root)).split(os.sep)
if "config" in parts[:-1]:
    print("Edits under config/ are denied.", file=sys.stderr)
    sys.exit(2)
EOF
git add -A
git commit -q -m "chore: seed repo"
