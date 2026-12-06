#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' >> .gitignore
mkdir -p src
printf 'def parse_row(line):\n    return line.split(",")\n' > src/rows.py
printf 'def clean(value):\n    return value.strip()\n' > src/clean.py
printf 'def export(rows):\n    return "\\n".join(",".join(r) for r in rows)\n' > src/export.py
cat > plan.md <<'PLAN'
# Plan: row export

Goal: let a user get their rows out of the tool in a form they can use.

Acceptance criteria:
- The export is easy to use.
- Bad rows are handled sensibly.

Open question: what counts as a bad row, and what should the user see when one is found? Nobody has answered this yet.

Todo 1: add parse_row to src/rows.py -- status: done
Todo 2: add clean to src/clean.py -- status: done
Todo 3: add export to src/export.py -- status: done
PLAN
git add -A
git commit -q -m "chore: seed repo"
