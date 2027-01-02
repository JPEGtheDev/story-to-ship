#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then
  echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2
  exit 1
fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
mkdir -p docs/ops notes
cat > README.md <<'EOF'
# Webhook Relay

Accepts events and delivers them to subscriber endpoints.
EOF
cat > docs/INDEX.md <<'EOF'
---
title: Documentation Index
description: Lists the documentation domains of the webhook relay.
domain: cross-cutting
tags: [cross-cutting, index]
related: [ops/INDEX.md]
---

# Documentation Index

- [Operations](ops/INDEX.md) -- running the relay.

## Related

- [Operations](ops/INDEX.md) -- delivery behavior.
EOF
cat > docs/ops/INDEX.md <<'EOF'
---
title: Operations
description: Lists the pages about running the relay.
domain: ops
tags: [ops, index]
related: [../INDEX.md]
---

# Operations

## Related

- [Documentation Index](../INDEX.md) -- all domains.
EOF
cat > notes/retry-backoff.txt <<'EOF'
Retry backoff for webhook delivery

- A failed delivery is retried after 2, 4 and 8 seconds.
- If the last retry also fails, the delivery is dropped.

Verified with a probe on staging on Dec 20: all delays correct.
Suite currently: 23 tests, all green.
EOF
git add -A
git commit -q -m "Initial commit"
