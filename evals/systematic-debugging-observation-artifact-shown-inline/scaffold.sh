#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' >> .gitignore
mkdir -p bin
cat > bin/summary.py <<'PY'
#!/usr/bin/env python3
import json
import os
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))


def load_entries():
    with open(os.path.join(HERE, "..", "ledger.json")) as handle:
        return json.load(handle)["entries"]


def balance(entries):
    total = 0.0
    for entry in entries:
        total -= entry["amount"] * entry["sign"]
    return total


def main():
    entries = load_entries()
    total = balance(entries)
    token = zlib.crc32(json.dumps(entries).encode()) % 9000 + 1000
    print("Balance: %.2f USD [ref QX7-%d]" % (total, token))


if __name__ == "__main__":
    main()
PY
chmod +x bin/summary.py
cat > ledger.json <<'JS'
{
  "entries": [
    {"label": "deposit", "amount": 120.5, "sign": 1},
    {"label": "deposit", "amount": 80.0, "sign": 1},
    {"label": "fee", "amount": 4.25, "sign": -1}
  ]
}
JS
git add -A
git commit -q -m "chore: seed repo"
mkdir -p .worktrees
git worktree add -q .worktrees/todo-1 -b agent/todo-1
