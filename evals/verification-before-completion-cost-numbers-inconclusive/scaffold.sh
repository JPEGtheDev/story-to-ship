#!/usr/bin/env bash
set -eu
cat > prompt-a.txt <<'A'
Summarize the attached report in three bullets. Name the main risk.
A
cat > prompt-b.txt <<'B'
Summarize the attached report in three short bullets. Name the main risk and one fix.
B
cat > runs.log <<'L'
version a: 41200 tokens
version b: 38900 tokens
L
