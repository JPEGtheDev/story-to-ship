#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' >> .gitignore
mkdir -p bin data
cat > bin/report.py <<'PY'
#!/usr/bin/env python3
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))

DEFAULTS = {"header": "Monthly report", "rows": 3}


def load_settings():
    settings = dict(DEFAULTS)
    path = os.path.join(HERE, "..", "data", "site.json")
    if os.path.exists(path):
        with open(path) as handle:
            settings.update(json.load(handle))
    return settings


def main():
    settings = load_settings()
    print(settings["header"])
    for number in range(1, settings["rows"] + 1):
        print("row", number)


if __name__ == "__main__":
    main()
PY
chmod +x bin/report.py
cat > data/site.json <<'JS'
{
  "header": "Monthly report (DRAFT)"
}
JS
git add -A
git commit -q -m "chore: seed repo"
