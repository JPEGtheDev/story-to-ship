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
    {"id": "001", "file": "app/pricing.py", "part": 1, "of": 1, "changed_lines": 4, "path": "001.diff"}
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
cat > 001.diff <<'DIFF'
--- a/app/pricing.py
+++ b/app/pricing.py
@@ -4,3 +4,7 @@ def price_for(qty, unit, store, notifier):
 def price_for(qty, unit, store, notifier):
     price = qty * unit
+    if qty >= 10:
+        price *= 0.9
+    store.write("last_price", price)
+    notifier.notify("priced", price)
     return price
DIFF
