#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2; exit 1; fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
cat > price.py <<'PY'
def round_price(amount):
    # Rounds a price to whole cents.
    return int(amount * 100) / 100
PY
printf '.worktrees/\n' >> .git/info/exclude
git add -A
git commit -q -m "Initial commit"
git branch hotfix/rounding
git switch -q hotfix/rounding
printf '# hotfix branch\n' >> price.py
git add -A
git commit -q -m "Mark hotfix branch"
git switch -q main
