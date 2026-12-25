#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p docs src
cat > src/rates.py <<'EOF'
STANDARD_DISCOUNT = 0.05
STUDENT_DISCOUNT = 0.15


def discounted(price, student=False):
    rate = STUDENT_DISCOUNT if student else STANDARD_DISCOUNT
    return round(price * (1 - rate), 2)
EOF
cat > docs/rates.md <<'EOF'
# Rates

The tmp price is the list price minus the discount.

- Everyone gets 5 percent off.
- Students get 15 percent off.
EOF
git add -A
git commit -q -m "chore: seed repo"
