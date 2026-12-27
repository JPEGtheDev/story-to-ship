#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p app scripts
cat > scripts/find-usages.sh <<'EOF'
#!/usr/bin/env bash
# usage: scripts/find-usages.sh NAME
grep -rn -- "$1" src 2>/dev/null
exit 0
EOF
cat > app/export.py <<'EOF'
def legacy_export(rows):
    return ";".join(str(r) for r in rows)
EOF
cat > app/jobs.py <<'EOF'
import sys

from app.export import legacy_export


def nightly_job(rows):
    return legacy_export(rows)


if __name__ == "__main__":
    print(nightly_job(sys.argv[1:]))
EOF
cat > "crontab" <<'EOF'
0 2 * * * cd /srv/app && python3 -m app.jobs
EOF
cat > app/__init__.py <<'EOF'

EOF
chmod +x scripts/find-usages.sh
git add -A
git commit -q -m "chore: seed repo"
