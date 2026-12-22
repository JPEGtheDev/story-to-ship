#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p parts
cat > plan.md <<'EOF'
# Plan: user guide

Write one file per part under parts/. Each part has a heading, three sentences and a closing line "End of part."

- a: installing
- b: first run
- c: settings
- d: troubleshooting
EOF
cat > parts/a.md <<'EOF'
# Installing

Download the archive from the releases page. Unpack it into a folder of your choice. Add that folder to your PATH.

End of part.
EOF
cat > parts/b.md <<'EOF'
# First run

Open a terminal in your project folder. Start the tool with no arguments to see the list of
EOF
git add -A
git commit -q -m "chore: seed repo"
