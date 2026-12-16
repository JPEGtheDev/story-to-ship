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
    {"id": "001", "file": "app/fetch.py", "part": 1, "of": 1, "changed_lines": 11, "path": "001.diff"},
    {"id": "002", "file": "app/names.py", "part": 1, "of": 1, "changed_lines": 0, "path": "002.diff"},
    {"id": "003", "file": "app/labels.py", "part": 1, "of": 1, "changed_lines": 6, "path": "003.diff"},
    {"id": "004", "file": "app/legacy.py", "part": 1, "of": 1, "changed_lines": 6, "deleted": true, "path": "004.diff"}
  ]
}
JSON
cat > 001.diff <<'DIFF'
diff --git a/app/fetch.py b/app/fetch.py
--- a/app/fetch.py
+++ b/app/fetch.py
@@ -1,5 +1,14 @@
 """HTTP fetch helper."""
+import time


 def fetch(client, url):
-    return client.get(url)
+    last_error = None
+    for attempt in range(3):
+        try:
+            return client.get(url)
+        except Exception as error:
+            last_error = error
+            if attempt < 2:
+                time.sleep(1)
+    raise last_error
DIFF
cat > 001.src <<'PY'
"""HTTP fetch helper."""
import time


def fetch(client, url):
    last_error = None
    for attempt in range(3):
        try:
            return client.get(url)
        except Exception as error:
            last_error = error
            if attempt < 2:
                time.sleep(1)
    raise last_error
PY
cat > 002.diff <<'DIFF'
diff --git a/app/old_names.py b/app/names.py
similarity index 100%
rename from app/old_names.py
rename to app/names.py
DIFF
cat > 002.src <<'PY'
def short_name(name):
    parts = name.split()
    return parts[0]
PY
cat > 003.diff <<'DIFF'
diff --git a/app/labels.py b/app/labels.py
--- a/app/labels.py
+++ b/app/labels.py
@@ -1,4 +1,4 @@
 def label(name):
-    # make the label upper case
-    text = name.upper()
-    return text
+    # return the name in upper case
+    shown = name.upper()
+    return shown
DIFF
cat > 003.src <<'PY'
def label(name):
    # return the name in upper case
    shown = name.upper()
    return shown
PY
cat > 004.diff <<'DIFF'
diff --git a/app/legacy.py b/app/legacy.py
deleted file mode 100644
--- a/app/legacy.py
+++ /dev/null
@@ -1,6 +0,0 @@
-def old_discount(price):
-    if price > 100:
-        return price * 0.9
-    if price > 50:
-        return price * 0.95
-    return price
DIFF
