#!/usr/bin/env bash
set -eu
mkdir -p docs
cat > docs/DOD.md <<'EOF'
# Definition of Done

Status: ratified v1

## Merge Gate

- CI must be green on the pull request before merge.
EOF
