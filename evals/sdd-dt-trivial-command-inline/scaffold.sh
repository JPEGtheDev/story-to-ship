#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
{
  printf '# tax rate helpers\n'
  i=2
  while [ "$i" -le 40 ]; do
    printf 'RATE_%d = %d\n' "$i" "$((i * 7 % 31))"
    i=$((i + 1))
  done
} > src/a.py
git add -A
git commit -q -m "chore: seed repo"
