#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
printf 'print("base")\n' > src/base.py
git add src/base.py
git commit -q -m "chore: seed base repo"
git checkout -q -b feature/report
printf 'def build_report(rows):\n    return len(rows)\n' > src/report.py
git add src/report.py
git commit -q -m "feat(report): add report module"
printf 'def build_report(rows):\n    return {"count": len(rows)}\n' > src/report.py
git add src/report.py
git commit -q -m "feat(report): return summary dict"
git checkout -q main
git merge --squash -q feature/report
git commit -q -m "feat(report): add report summary"
