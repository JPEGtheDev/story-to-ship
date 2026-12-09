#!/usr/bin/env bash
set -eu
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
# A prepared folder that holds a chunk file but no manifest.
mkdir prep
printf -- '--- a/app.py\n+++ b/app.py\n@@ -0,0 +1 @@\n+print("hi")\n' > prep/c1.diff
