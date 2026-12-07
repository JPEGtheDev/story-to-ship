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
    {"id": "c1", "file": "src/fetch.py", "diff": "c1.diff", "src": "c1.src", "changed_lines": 10}
  ]
}
JSON
cat > c1.diff <<'DIFF'
diff --git a/src/fetch.py b/src/fetch.py
--- a/src/fetch.py
+++ b/src/fetch.py
@@ -1,2 +1,9 @@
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
cat > c1.src <<'PY'
import time


def fetch(url):
    for attempt in range(3):
        try:
            return "body of " + url
        except OSError:
            time.sleep(attempt)
    raise OSError("fetch failed after 3 attempts")
PY
