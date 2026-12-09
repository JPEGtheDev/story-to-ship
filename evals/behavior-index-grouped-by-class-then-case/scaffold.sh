#!/usr/bin/env bash
set -eu
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
# The prepared folder: a manifest plus, per chunk, one diff and one source file as of the end commit.
mkdir prep
cd prep
cat > manifest.json <<'JSON'
{
  "start": "base",
  "end": "head",
  "chunks": [
    {"id": "001", "file": "app/pricing.py", "part": 1, "of": 1, "changed_lines": 2, "path": "001.diff"},
    {"id": "002", "file": "app/store.py", "part": 1, "of": 1, "changed_lines": 1, "path": "002.diff"},
    {"id": "003", "file": "app/notify.py", "part": 1, "of": 1, "changed_lines": 1, "path": "003.diff"}
  ]
}
JSON
cat > 001.src <<'PY'
"""Price calculator."""


def price_for(qty, unit):
    price = qty * unit
    if qty >= 10:
        price *= 0.9
    return price
PY
cat > 002.src <<'PY'
"""Keeps the last price."""


def remember(store, price):
    store.write("last_price", price)
    return price
PY
cat > 003.src <<'PY'
"""Tells the shop about a price."""


def announce(notifier, price):
    notifier.notify("priced", price)
    return price
PY
cat > 001.diff <<'DIFF'
--- a/app/pricing.py
+++ b/app/pricing.py
@@ -5,2 +5,4 @@ def price_for(qty, unit):
     price = qty * unit
+    if qty >= 10:
+        price *= 0.9
     return price
DIFF
cat > 002.diff <<'DIFF'
--- a/app/store.py
+++ b/app/store.py
@@ -4,2 +4,3 @@ def remember(store, price):
 def remember(store, price):
+    store.write("last_price", price)
     return price
DIFF
cat > 003.diff <<'DIFF'
--- a/app/notify.py
+++ b/app/notify.py
@@ -4,2 +4,3 @@ def announce(notifier, price):
 def announce(notifier, price):
+    notifier.notify("priced", price)
     return price
DIFF
