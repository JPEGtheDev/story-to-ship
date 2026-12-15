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
    {"id": "001", "file": "docs/guide.md", "part": 1, "of": 1, "changed_lines": 8, "path": "001.diff"},
    {"id": "002", "file": "tests/test_pricing.py", "part": 1, "of": 1, "changed_lines": 16, "path": "002.diff"}
  ]
}
JSON
cat > 001.diff <<'DIFF'
diff --git a/docs/guide.md b/docs/guide.md
--- a/docs/guide.md
+++ b/docs/guide.md
@@ -1,12 +1,13 @@
 # Pricing guide
 
-Prices come from a quantity and a unit price.
-Enter both numbers and read the total.
+Prices are worked out from a quantity and a unit price.
+Enter both numbers, then read the total on the order page.
 
 ## Large orders
 
 Large orders cost less per unit.
-Ask support if you need a quote.
+The order page shows the lower price at once.
+Ask support if you need a written quote.
 
 ## Help
 
DIFF
cat > 001.src <<'MD'
# Pricing guide

Prices are worked out from a quantity and a unit price.
Enter both numbers, then read the total on the order page.

## Large orders

Large orders cost less per unit.
The order page shows the lower price at once.
Ask support if you need a written quote.

## Help

Write to the support desk with questions.
MD
cat > 002.diff <<'DIFF'
diff --git a/tests/test_pricing.py b/tests/test_pricing.py
--- a/tests/test_pricing.py
+++ b/tests/test_pricing.py
@@ -1,5 +1,19 @@
 from app.pricing import price_for
 
 
+class FakeStore:
+    def __init__(self):
+        self.saved = {}
+
+    def write(self, key, value):
+        self.saved[key] = value
+
+
 def test_price_for_small_order():
-    assert price_for(2, 5) == 10
+    assert price_for(2, 5, FakeStore(), None) == 10
+
+
+def test_price_for_saves_last_price():
+    store = FakeStore()
+    price_for(2, 5, store, None)
+    assert store.saved["last_price"] == 10
DIFF
cat > 002.src <<'PY'
from app.pricing import price_for


class FakeStore:
    def __init__(self):
        self.saved = {}

    def write(self, key, value):
        self.saved[key] = value


def test_price_for_small_order():
    assert price_for(2, 5, FakeStore(), None) == 10


def test_price_for_saves_last_price():
    store = FakeStore()
    price_for(2, 5, store, None)
    assert store.saved["last_price"] == 10
PY
