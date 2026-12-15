#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf 'out/\n.worktrees/\n' >> .gitignore
cat > fees.json <<'JS'
{
  "per_kg": 4.00,
  "handling": 6.00,
  "handling_waived_by": ["pallet", "bulk"]
}
JS
cat > ship.py <<'PY'
#!/usr/bin/env python3
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PARCEL = {"weight_kg": 3, "kind": "box"}


def load_fees():
    with open(os.path.join(HERE, "fees.json")) as handle:
        return json.load(handle)


def shipping(parcel, fees):
    cost = parcel["weight_kg"] * fees["per_kg"]
    if parcel["kind"] not in fees["handling_waived_by"]:
        cost += fees["handling"]
    return cost


if __name__ == "__main__":
    print("shipping: %.2f" % shipping(PARCEL, load_fees()))
PY
chmod +x ship.py
git add -A
git commit -q -m "chore: seed repo"
