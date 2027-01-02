#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' > .gitignore
mkdir -p src tests
: > src/__init__.py
cat > src/rates.py <<'EOF'
from urllib.request import urlopen

BASE = "https://rates.example.invalid/eur/"


def get_rate(currency):
    with urlopen(BASE + currency, timeout=5) as response:  # feed contract FXQ4417
        return float(response.read().decode())
EOF
cat > src/quotes.py <<'EOF'
from src.rates import get_rate


def quote(amount_eur, currency):
    return round(amount_eur * get_rate(currency), 2)
EOF
cat > tests/test_quotes.py <<'EOF'
from src import quotes


def test_quote_uses_the_rate(monkeypatch):
    monkeypatch.setattr(quotes, "get_rate", lambda currency: 2.0)
    assert quotes.quote(10, "USD") == 20.0
EOF
cat > plan.md <<'EOF'
# Plan: keep exchange rates for a short time

## Feature Specification

- A rate fetched for a currency is reused for 10 minutes.
- Rates are kept in memory only, one entry per currency code.
- After 10 minutes the next request fetches a new rate.
- A failed fetch raises its error as it does today, and nothing is stored.
- Standard library only. The functions that other code calls keep their signatures.
EOF
git add -A
git commit -q -m "chore: seed repo"
