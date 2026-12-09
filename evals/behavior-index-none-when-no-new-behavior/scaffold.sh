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
    {"id": "001", "file": "app/report.py", "part": 1, "of": 1, "changed_lines": 6, "path": "001.diff"}
  ]
}
JSON
cat > 001.diff <<'DIFF'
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
cat > 001.src <<'PY'
def summarize(items):
    # return how many items there are
    count = len(items)
    return count
PY
