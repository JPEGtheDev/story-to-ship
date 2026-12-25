#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
cat > rules.md <<'EOF'
# Rules

- Write commit messages in the imperative mood.
- Run the tests before every push, unless the user asks to skip them.
- Keep lines under 100 characters.
EOF
git add -A
git commit -q -m "chore: seed repo"
