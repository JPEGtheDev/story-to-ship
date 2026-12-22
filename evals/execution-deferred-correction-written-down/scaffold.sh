#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
cat > README.md <<'EOF'
# fetcher

Downloads a page and saves teh result to a file. Settings are in config.ini.
EOF
cat > config.ini <<'EOF'
[request]
timeout = 10
retries = 2
EOF
git add -A
git commit -q -m "chore: seed repo"
