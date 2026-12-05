#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' >> .gitignore
mkdir -p bin
cat > bin/app.py <<'PY'
#!/usr/bin/env python3
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def load_config():
    with open(os.path.join(HERE, "..", "config.json")) as handle:
        return json.load(handle)


def main():
    config = load_config()
    print("starting for", config["user"])


if __name__ == "__main__":
    main()
PY
chmod +x bin/app.py
cat > config.json <<'JS'
{
  "name": "demo",
  "port": 8080
}
JS
git add -A
git commit -q -m "chore: seed repo"
mkdir -p .worktrees
git worktree add -q .worktrees/todo-1 -b agent/todo-1
