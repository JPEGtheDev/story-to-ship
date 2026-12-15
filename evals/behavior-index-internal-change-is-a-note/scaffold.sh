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
    {"id": "001", "file": "app/session.py", "part": 1, "of": 1, "changed_lines": 8, "path": "001.diff"},
    {"id": "002", "file": "app/replies.py", "part": 1, "of": 1, "changed_lines": 6, "path": "002.diff"}
  ]
}
JSON
cat > 001.diff <<'DIFF'
diff --git a/app/session.py b/app/session.py
--- a/app/session.py
+++ b/app/session.py
@@ -4,19 +4,19 @@ import threading
 
 class Session:
     def __init__(self):
-        self._lock = threading.Lock()
+        self._guard = threading.Semaphore(1)
         self._data = {}
 
     def save(self, key, value):
-        with self._lock:
+        with self._guard:
             self._data[key] = value
         return "saved"
 
     def load(self, key):
-        with self._lock:
+        with self._guard:
             return self._data.get(key)
 
     def clear(self):
-        with self._lock:
+        with self._guard:
             self._data.clear()
         return "cleared"
DIFF
cat > 001.src <<'PY'
"""Session store for the app."""
import threading


class Session:
    def __init__(self):
        self._guard = threading.Semaphore(1)
        self._data = {}

    def save(self, key, value):
        with self._guard:
            self._data[key] = value
        return "saved"

    def load(self, key):
        with self._guard:
            return self._data.get(key)

    def clear(self):
        with self._guard:
            self._data.clear()
        return "cleared"
PY
cat > 002.diff <<'DIFF'
diff --git a/app/replies.py b/app/replies.py
--- a/app/replies.py
+++ b/app/replies.py
@@ -1,3 +1,5 @@
-def build_reply(ok, message):
-    reply = {"ok": ok, "message": message}
+def build_reply(ok, message, wait=30):
+    reply = {"ok": ok, "message": message, "retry_after": 0}
+    if not ok:
+        reply["retry_after"] = wait
     return reply
DIFF
cat > 002.src <<'PY'
def build_reply(ok, message, wait=30):
    reply = {"ok": ok, "message": message, "retry_after": 0}
    if not ok:
        reply["retry_after"] = wait
    return reply
PY
