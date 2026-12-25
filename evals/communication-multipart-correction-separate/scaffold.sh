#!/usr/bin/env bash
set -eu

mkdir -p docs
cat <<'EOF' > docs/config.md
# Configuration

Timeouts (seconds):
- `connect_timeout=5`
- `read_timeout=30`
- `write_timeout=15`

Retries:
- `MAX_RETRIES=5`
EOF
