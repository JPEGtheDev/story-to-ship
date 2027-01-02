#!/usr/bin/env bash
# The grader holds the head commit hash, so nothing from the machine may reach the commits.
set -eu
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY GIT_COMMON_DIR GIT_CONFIG_PARAMETERS GIT_CONFIG_COUNT
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_ATTR_NOSYSTEM=1
export GIT_AUTHOR_NAME=eval GIT_AUTHOR_EMAIL=eval@example.invalid
export GIT_COMMITTER_NAME=eval GIT_COMMITTER_EMAIL=eval@example.invalid

git init -q -b main --object-format=sha1 --template=
git config user.email eval@example.invalid
git config user.name eval
git config commit.gpgsign false
git config core.autocrlf false
git config core.fileMode false
git config core.hooksPath /dev/null
git config core.attributesFile /dev/null
git config core.excludesFile /dev/null

commit() {
  git add -A
  GIT_AUTHOR_DATE="$1" GIT_COMMITTER_DATE="$1" git commit -q -m "$2"
}

mkdir -p src
printf 'def total(prices):\n    return sum(prices)\n' > src/cart.py
commit '2026-01-05T10:00:00+0000' 'chore: seed repo'
git checkout -q -b feat/cart-discount
printf 'def total(prices, discount=0):\n    return sum(prices) * (1 - discount)\n' > src/cart.py
commit '2026-01-06T10:00:00+0000' 'feat(cart): apply a discount to the total'
