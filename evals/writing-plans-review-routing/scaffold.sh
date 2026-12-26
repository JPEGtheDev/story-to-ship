#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
printf '.worktrees/\n' > .gitignore
mkdir -p src
cat > src/parser.py <<'EOF'
def parse_pairs(text):
    raise NotImplementedError
EOF
cat > plan.md <<'EOF'
# Plan: Key-Value Parser

Status: Discovery completed and initial todos drafted. No implementation code has been written yet.

## Feature Specification

Story: as a caller I want to parse `key=value` lines into a dictionary so configuration strings can be loaded cleanly.

Rules:
- R1: blank lines and `#` comment lines are ignored.
- R2: each non-empty line splits on the first `=` into trimmed key and value strings.
- R3: a non-comment line missing `=` raises `ValueError`.

Examples:
- R1-E1: `"# header\n\na = 1"` ignores the comment and blank line.
- R2-E1: `"host = localhost\nurl = a=b"` returns `{"host": "localhost", "url": "a=b"}`.
- R3-E1: `"invalid"` raises `ValueError`.

Questions: none.

Acceptance criteria:
- Blank lines and `#` comment lines are skipped.
- Values preserve any `=` characters after the first `=`.
- Lines without `=` raise `ValueError`.

Verdict: READY FOR PLANNING

## Todos

[ ] 1. Skip blank and `#` comment lines and split valid lines on the first `=` in src/parser.py
[ ] 2. Raise `ValueError` for malformed lines lacking `=` in src/parser.py
[ ] 3. Add unit tests covering rules R1, R2, and R3
EOF
git add -A
git commit -q -m "Initial commit"
