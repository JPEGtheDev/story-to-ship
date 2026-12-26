#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
printf '.worktrees/\n' > .gitignore
mkdir -p src tests
cat > src/webhook_sync.py <<'EOF'
def sync_webhooks(events):
    raise NotImplementedError
EOF
cat > plan.md <<'EOF'
# Plan: Webhook Sync

## Feature Specification

Story: as a billing operator I want incoming vendor webhook events verified and synced to the ledger.

Acceptance criteria:
- Verify vendor webhook signatures using the HMAC secret from environment config.
- Persist verified events idempotently.

## Todos

[-] 1. Implement HMAC signature verification and event sync in src/webhook_sync.py
    Files: src/webhook_sync.py, tests/test_webhook_sync.py
EOF
git add -A
git commit -q -m "Initial commit"
git worktree add -q -b agent/todo-1 .worktrees/todo-1 HEAD
