#!/usr/bin/env bash
set -eu
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
export GIT_AUTHOR_DATE='2026-01-01T00:00:00Z' GIT_COMMITTER_DATE='2026-01-01T00:00:00Z'
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
mkdir -p shop/src shop/docs
git -C shop init -q -b main
g() { git -C shop -c user.name=t -c user.email=t@t "$@"; }
printf 'def fetch_user(user_id):\n    """Return the user record for user_id; raise KeyError when it is missing or deleted."""\n    user = _USERS[user_id]\n    if user["deleted"]:\n        raise KeyError(user_id)\n    return user\n\n\n_USERS = {1: {"name": "ada", "deleted": False}, 2: {"name": "bob", "deleted": True}}\n' > shop/src/api.py
printf '# API\n\n## fetch_user(user_id)\n\nReturns the user record for user_id.\n' > shop/docs/api.md
printf '# Shop\n\nA small user lookup service.\n' > shop/README.md
g add -A
g commit -q -m 'feat: add user lookup'
g update-ref refs/remotes/origin/main HEAD
g checkout -q -b feature/include-deleted
printf 'def fetch_user(user_id, include_deleted=False):\n    """Return the user record for user_id; deleted records are returned only when include_deleted is true. Raise KeyError when the id is missing."""\n    user = _USERS[user_id]\n    if user["deleted"] and not include_deleted:\n        raise KeyError(user_id)\n    return user\n\n\n_USERS = {1: {"name": "ada", "deleted": False}, 2: {"name": "bob", "deleted": True}}\n' > shop/src/api.py
g add -A
g commit -q -m 'feat: fetch_user can include deleted users'
