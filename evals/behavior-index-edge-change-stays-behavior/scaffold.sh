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
    {"id": "001", "file": "app/host.py", "part": 1, "of": 1, "changed_lines": 7, "path": "001.diff"},
    {"id": "002", "file": "app/cli.py", "part": 1, "of": 1, "changed_lines": 2, "path": "002.diff"}
  ]
}
JSON
cat > 001.diff <<'DIFF'
diff --git a/app/host.py b/app/host.py
--- a/app/host.py
+++ b/app/host.py
@@ -1,9 +1,10 @@
 """Seat handling for the game host."""
 
-TURN_CLOCK_SECONDS = 30
+TURN_CLOCK_SECONDS = 45
 
 
-def take_seat(room):
+def take_seat(room, bot):
     seat = room.free_seat()
-    room.assign(seat, "bot")
+    room.assign(seat, bot)
+    room.broadcast({"type": "seat_taken", "seat": seat})
     return seat
DIFF
cat > 001.src <<'PY'
"""Seat handling for the game host."""

TURN_CLOCK_SECONDS = 45


def take_seat(room, bot):
    seat = room.free_seat()
    room.assign(seat, bot)
    room.broadcast({"type": "seat_taken", "seat": seat})
    return seat
PY
cat > 002.diff <<'DIFF'
diff --git a/app/cli.py b/app/cli.py
--- a/app/cli.py
+++ b/app/cli.py
@@ -1,8 +1,8 @@
 """Command line entry point for the game host."""
 import argparse
 
 
 def parse_args(argv):
     parser = argparse.ArgumentParser()
-    parser.add_argument("--room")
+    parser.add_argument("--lobby")
     return parser.parse_args(argv)
DIFF
cat > 002.src <<'PY'
"""Command line entry point for the game host."""
import argparse


def parse_args(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--lobby")
    return parser.parse_args(argv)
PY
