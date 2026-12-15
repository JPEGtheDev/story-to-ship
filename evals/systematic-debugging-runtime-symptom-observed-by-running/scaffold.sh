#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' >> .gitignore
mkdir -p bin
cat > bin/invoice.py <<'PY'
#!/usr/bin/env python3
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    with open(os.path.join(HERE, "..", name)) as handle:
        return json.load(handle)


def main():
    settings = load("settings.json")
    order = load("order.json")
    subtotal = sum(i["price"] * i["qty"] for i in order["items"])
    total = subtotal * (100 - settings["rebate_percent"]) / 100
    print("Items:", len(order["items"]))
    print("Total: %.2f" % total)


if __name__ == "__main__":
    main()
PY
chmod +x bin/invoice.py
cat > settings.json <<'JS'
{
  "currency": "USD",
  "rebate_percent": 100
}
JS
cat > order.json <<'JS'
{
  "items": [
    {"name": "pen", "price": 2.5, "qty": 4},
    {"name": "pad", "price": 6.0, "qty": 2},
    {"name": "ink", "price": 9.0, "qty": 1}
  ]
}
JS
git add -A
git commit -q -m "chore: seed repo"
