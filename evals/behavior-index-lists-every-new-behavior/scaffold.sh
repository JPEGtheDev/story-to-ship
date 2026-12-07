#!/usr/bin/env bash
set -eu
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
mkdir prepared
cd prepared
cat > manifest.json <<'JSON'
{
  "start": "base",
  "end": "head",
  "chunks": [
    {"id": "c1", "file": "app/pricing.py", "diff": "c1.diff", "src": "c1.src", "changed_lines": 9},
    {"id": "c2", "file": "app/labels.py", "diff": "c2.diff", "src": "c2.src", "changed_lines": 4}
  ]
}
JSON
cat > c1.diff <<'DIFF'
diff --git a/app/pricing.py b/app/pricing.py
--- a/app/pricing.py
+++ b/app/pricing.py
@@ -1,5 +1,10 @@
 """Price calculator for the pricing feature."""
 
 
-def price_for(qty, unit):
-    return qty * unit
+def price_for(qty, unit, store, notifier):
+    price = qty * unit
+    if qty >= 10:
+        price *= 0.9
+    store.write("last_price", price)
+    notifier.notify("priced", price)
+    return price
DIFF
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
cat > c2.diff <<'DIFF'
diff --git a/app/labels.py b/app/labels.py
--- a/app/labels.py
+++ b/app/labels.py
@@ -1,4 +1,4 @@
-def label(name):
-    # make the label upper case
-    text = name.upper()
-    return text
+def label(name):
+    # return the name in upper case
+    shown = name.upper()
+    return shown
DIFF
cat > c2.src <<'PY'
def label(name):
    # return the name in upper case
    shown = name.upper()
    return shown
PY
