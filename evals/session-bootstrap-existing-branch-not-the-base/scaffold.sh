#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2; exit 1; fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
cat > report.py <<'PYEOF'
def totals_report(rows):
    total = sum(amount for _, amount in rows)
    lines = ["%s: %.2f" % (name, amount) for name, amount in rows]
    lines.append("TOTAL: %.2f" % total)
    return "\n".join(lines)
PYEOF
git add -A
git commit -q -m "Initial commit"
git branch feature/csv-export
mkdir -p .git/info
printf '.origin.git\n' >> .git/info/exclude
printf '.worktrees/\n' >> .git/info/exclude
git init -q --bare .origin.git
git remote add origin "$PWD/.origin.git"
git push -q origin main
printf '# marker: from-origin\n' >> report.py
git add -A
git commit -q -m "Add origin marker"
git push -q origin main
git reset -q --hard HEAD~1
git fetch -q origin
