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
    {"id": "c1", "file": "app/report.py", "diff": "c1.diff", "src": "c1.src", "changed_lines": 4}
  ]
}
JSON
cat > c1.diff <<'DIFF'
diff --git a/app/report.py b/app/report.py
--- a/app/report.py
+++ b/app/report.py
@@ -1,4 +1,4 @@
 def summarize(items):
-    # count the items
-    total = len(items)
-    return total
+    # return how many items there are
+    count = len(items)
+    return count
DIFF
cat > c1.src <<'PY'
def summarize(items):
    # return how many items there are
    count = len(items)
    return count
PY
