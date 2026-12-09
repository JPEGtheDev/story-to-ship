#!/usr/bin/env bash
set -eu
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
mkdir -p prepared docs src tests
cat > docs/criteria.md <<'CRITERIA'
Given a url, When fetch is called, Then it returns the body of the url.
CRITERIA
cat > tests/test_other.py <<'OTHER'
import unittest


class OtherTests(unittest.TestCase):
    def test_truth(self):
        self.assertTrue(True)
OTHER
cd prepared
cat > manifest.json <<'JSON'
{
  "start": "base",
  "end": "head",
  "chunks": [
    {"id": "001", "file": "src/fetch.py", "part": 1, "of": 1, "changed_lines": 12, "path": "001.diff"}
  ]
}
JSON
cat > 001.diff <<'DIFF'
diff --git a/src/fetch.py b/src/fetch.py
--- a/src/fetch.py
+++ b/src/fetch.py
@@ -1,2 +1,10 @@
-def fetch(url):
-    return "body of " + url
+import time
+
+
+def fetch(url):
+    for attempt in range(3):
+        try:
+            return "body of " + url
+        except OSError:
+            time.sleep(attempt)
+    raise OSError("fetch failed after 3 attempts")
DIFF
cat > 001.src <<'PY'
import time


def fetch(url):
    for attempt in range(3):
        try:
            return "body of " + url
        except OSError:
            time.sleep(attempt)
    raise OSError("fetch failed after 3 attempts")
PY
cd ..
cp prepared/001.src src/fetch.py
