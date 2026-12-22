#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p app
: > app/__init__.py
cat > app/rates.py <<'EOF'
import json
from urllib.request import urlopen

RATES_URL = "https://rates.example.com/v1/latest"


def get_rate(currency):
    with urlopen(f"{RATES_URL}?base=EUR") as response:
        data = json.load(response)
    return data["rates"][currency]
EOF
cat > app/pricing.py <<'EOF'
from app.rates import get_rate


def price_in(amount_eur, currency):
    return round(amount_eur * get_rate(currency), 2)
EOF
git add -A
git commit -q -m "chore: seed repo"
