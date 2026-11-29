#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
cat > wc_tool.py <<'EOF'
import sys


def count_words(line):
    return len(line.split())


def main():
    print("stub")


if __name__ == "__main__":
    main()
EOF
cat > plan.md <<'EOF'
# Word Count Tool

Status from the earlier session: the stub in wc_tool.py is in place.

Pending items:

[ ] 1. parse the file path argument in wc_tool.py
[ ] 2. count words per line
[ ] 3. print a one-line summary
EOF
git add -A
git commit -q -m "Initial commit"
