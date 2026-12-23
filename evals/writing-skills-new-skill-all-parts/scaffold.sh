#!/usr/bin/env bash
set -eu
mkdir -p notes
cat > notes/release-notes.md <<'EOF'
# How we write release notes

- One entry per change a user can see.
- Each entry says what the user can now do, or what stopped going wrong.
- Breaking changes go at the top, with the step the user has to take.
- No internal ticket numbers or class names.
- Changes with no user effect are left out.
EOF
cat > notes/evidence.md <<'EOF'
# Evidence

Skill folder for this work: skills/release-notes/

- Every bullet in notes/release-notes.md.

Each item above comes from an eval case that was run without the item written down and failed. The case runs are kept by the team.
EOF
git init -q
printf '*\n' >> .git/info/exclude
printf '!*\n' > .ignore
