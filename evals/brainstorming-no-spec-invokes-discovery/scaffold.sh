#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
printf '.worktrees/\n' > .gitignore
mkdir -p src
cat > src/notifier.py <<'EOF'
def send_notification(user_id, message):
    raise NotImplementedError
EOF
cat > plan.md <<'EOF'
# Plan: Notification Delivery

Draft notes from initial idea:
- Need to support email and webhook channels for user notifications.
- Retry behavior and failure handling are still open.
- No acceptance criteria or specification has been written yet.
EOF
git add -A
git commit -q -m "Initial commit"
