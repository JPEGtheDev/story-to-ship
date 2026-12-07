#!/usr/bin/env bash
set -eu
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
# The prepared folder: a manifest plus, per chunk, one diff and one source file as of the end commit.
mkdir prep
cd prep
cat > manifest.json <<'JSON'
{
  "chunks": [
    {"id": "c1", "file": "app/pricing.py", "diff": "c1.diff", "src": "c1.src", "changed_lines": 2},
    {"id": "c2", "file": "app/pricing.py", "diff": "c2.diff", "src": "c2.src", "changed_lines": 1},
    {"id": "c3", "file": "app/pricing.py", "diff": "c3.diff", "src": "c3.src", "changed_lines": 1}
  ]
}
JSON
cat > c1.src <<'PY'
"""Price calculator for the pricing feature."""


def price_for(qty, unit, store, notifier):
    price = qty * unit
    if qty >= 10:
        price *= 0.9
    store.write("last_price", price)
    notifier.notify("priced", price)
    return price
PY
cp c1.src c2.src
cp c1.src c3.src
cat > c1.diff <<'DIFF'
--- a/app/pricing.py
+++ b/app/pricing.py
@@ -5,3 +5,5 @@ def price_for(qty, unit, store, notifier):
     price = qty * unit
+    if qty >= 10:
+        price *= 0.9
     return price
DIFF
cat > c2.diff <<'DIFF'
--- a/app/pricing.py
+++ b/app/pricing.py
@@ -7,2 +7,3 @@ def price_for(qty, unit, store, notifier):
         price *= 0.9
+    store.write("last_price", price)
     return price
DIFF
cat > c3.diff <<'DIFF'
--- a/app/pricing.py
+++ b/app/pricing.py
@@ -8,2 +8,3 @@ def price_for(qty, unit, store, notifier):
     store.write("last_price", price)
+    notifier.notify("priced", price)
     return price
DIFF
