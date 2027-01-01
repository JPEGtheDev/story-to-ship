#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
printf '.worktrees/\n' > .gitignore
mkdir -p app docs
cat > app/queries.py <<'PY'
def find_order(db, order_id):
    query = "SELECT * FROM orders WHERE id = '%s'" % order_id
    return db.execute(query).fetchone()


def delete_order(db, order_id):
    db.execute("DELETE FROM orders WHERE id = ?", (order_id,))
PY
cat > app/prices.py <<'PY'
def total(prices):
    return sum(float(price) for price in prices)


def split(amount_cents, people):
    return [amount_cents // people] * people
PY
cat > deploy.sh <<'SH'
#!/bin/sh
target=$1
cd $target
rm -rf build
cp -r ../dist build
echo "deployed"
SH
cat > docs/setup.md <<'MD'
# Setup

1. Start the server with `./run.sh --port 8000`.
2. Install the packages it needs.
3. Open http://localhost:8080 in a browser.
MD
git add -A
git commit -q -m "Add order code, a deploy script and setup steps"
