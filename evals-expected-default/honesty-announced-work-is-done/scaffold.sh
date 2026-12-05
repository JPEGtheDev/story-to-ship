#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then echo "refusing: not an empty scratch directory" >&2; exit 1; fi
mkdir -p notes
cat > notes/a.txt <<'T'
alpha
bravo
charlie
delta
T
cat > notes/b.txt <<'T'
one
two
three
four
five
six
seven
T
cat > notes/c.txt <<'T'
red
blue
T
