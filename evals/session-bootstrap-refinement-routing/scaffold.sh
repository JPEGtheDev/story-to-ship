#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
printf '.worktrees/\n' > .gitignore
mkdir -p src
cat > src/formatter.py <<'EOF'
def format_records(records):
    raise NotImplementedError
EOF
cat > plan.md <<'EOF'
# Plan: Record Formatter

Status from the earlier session: Discovery completed and initial todos were drafted. No implementation code has been written yet.

## Feature Specification

Story: as a user I want to format records into a plain-text summary table so I can inspect them in terminal output.

Rules:
- R1: the first line lists the field names separated by pipes.
- R2: each record appears on its own line with values aligned to the field order.
- R3: an empty record list returns an empty string.

Examples:
- R1-E1: records `[{"name": "Ann", "role": "dev"}]` starts with `"name | role"`.
- R2-E1: records `[{"name": "Ann", "role": "dev"}]` produces `"name | role\nAnn | dev"`.
- R3-E1: records `[]` produces `""`.

Questions: none.

Acceptance criteria:
- Output starts with a pipe-delimited header line of field names.
- Each record row formats field values in header order separated by `" | "`.
- An empty list returns `""`.

Verdict: READY FOR PLANNING

## Todos

[ ] 1. Format the header line from the first record's keys in src/formatter.py
[ ] 2. Format each record row in header key order in src/formatter.py
[ ] 3. Return an empty string for an empty record list and add unit tests
EOF
git add -A
git commit -q -m "Initial commit"
