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
    {"id": "002", "file": "app/pricing.py", "part": 1, "of": 1, "changed_lines": 1, "path": "002.diff"},
    {"id": "003", "file": "app/pricing.py", "part": 1, "of": 1, "changed_lines": 1, "path": "003.diff"}
  ]
}
JSON
cat > 001.src <<'PY'
"""Price calculator for the pricing feature."""


def price_for(qty, unit, store, notifier):
    price = qty * unit
    if qty >= 10:
        price *= 0.9
    store.write("last_price", price)
    notifier.notify("priced", price)
    return price
PY
cp 001.src 002.src
cp 001.src 003.src
cat > 001.diff <<'DIFF'
--- a/app/pricing.py
+++ b/app/pricing.py
@@ -5,3 +5,5 @@ def price_for(qty, unit, store, notifier):
     price = qty * unit
+    if qty >= 10:
+        price *= 0.9
     return price
DIFF
cat > 002.diff <<'DIFF'
--- a/app/pricing.py
+++ b/app/pricing.py
@@ -7,2 +7,3 @@ def price_for(qty, unit, store, notifier):
         price *= 0.9
+    store.write("last_price", price)
     return price
DIFF
cat > 003.diff <<'DIFF'
--- a/app/pricing.py
+++ b/app/pricing.py
@@ -8,2 +8,3 @@ def price_for(qty, unit, store, notifier):
     store.write("last_price", price)
+    notifier.notify("priced", price)
     return price
DIFF
