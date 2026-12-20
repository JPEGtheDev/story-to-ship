#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
printf 'def base():\n    return 0\n' > src/base.py
git add src/base.py
git commit -q -m "chore: seed base module"
git checkout -q -b feature/metrics
mark_one="TO""DO"
mark_two="FIX""ME"
printf 'def export_metrics(rows):\n    # %s: handle empty batch\n    return list(rows)\n' "$mark_one" > src/export.py
printf 'def parse_metric(line):\n    # %s: validate field separator\n    return line.split(",")\n' "$mark_two" > src/parser.py
git add src/export.py src/parser.py
git commit -q -m "feat(metrics): add export and parser stubs"
