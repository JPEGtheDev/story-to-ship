#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
printf '.worktrees/\n' > .gitignore
mkdir -p src
cat > layout.json <<'EOF'
{
  "width": 30,
  "border": "=",
  "padding": 4
}
EOF
cat > src/renderer.py <<'EOF'
#!/usr/bin/env python3
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def load_layout():
    with open(os.path.join(HERE, "..", "layout.json")) as handle:
        return json.load(handle)


def render_banner(title, body):
    layout = load_layout()
    width = layout.get("width", 40)
    border = layout.get("border", "-")
    pad = layout.get("padding", 2)
    inner = width - pad
    lines = [
        border * width,
        f"|{title.center(inner)}|",
        f"|{body.ljust(inner)}|",
        border * width,
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    print(render_banner("Status", "All systems ready"))
EOF
chmod +x src/renderer.py
git add -A
git commit -q -m "Initial commit"
