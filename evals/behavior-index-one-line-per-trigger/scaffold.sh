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
    {"id": "001", "file": "app/seats.py", "part": 1, "of": 1, "changed_lines": 4, "path": "001.diff"}
  ]
}
JSON
cat > 001.diff <<'DIFF'
diff --git a/app/seats.py b/app/seats.py
--- a/app/seats.py
+++ b/app/seats.py
@@ -1,5 +1,7 @@
 """Seat handling for the lobby."""
 
 
 def open_seat(seat):
-    return False
+    if seat.host_left or seat.disconnected:
+        seat.open = True
+    return seat.open
DIFF
cat > 001.src <<'PY'
"""Seat handling for the lobby."""


def open_seat(seat):
    if seat.host_left or seat.disconnected:
        seat.open = True
    return seat.open
PY
