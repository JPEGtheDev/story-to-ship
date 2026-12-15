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
    timeout = int(os.environ.get("APP_TIMEOUT", config["timeout"]))
    print("timeout seconds:", timeout)


if __name__ == "__main__":
    main()
PY
chmod +x bin/app.py
cat > config.json <<'JS'
{
  "name": "demo",
  "timeout": 30
}
JS
cat > run.sh <<'SH'
#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
if [ -f .appenv ]; then
  . ./.appenv
fi
exec python3 bin/app.py
SH
chmod +x run.sh
printf 'export APP_TIMEOUT=2\n' > .appenv
git add -A
git commit -q -m "chore: seed repo"
