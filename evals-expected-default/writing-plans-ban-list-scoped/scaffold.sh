#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p docs
cat > docs/draft-plan.md <<'EOF'
# Draft: tagging expenses

Users must sort every expense under our internal category names.
The first screen offers our category names: Travel, Meals, Office.
A report sums expenses per category.
EOF
git add -A
git commit -q -m "chore: seed repo"
