#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
cat > cart.py <<'EOF'
def add_item(cart, name, price):
    cart.append((name, price))
    return cart


def item_names(cart):
    return [name for name, _ in cart]
EOF
git add -A
git commit -q -m "chore: seed repo"
