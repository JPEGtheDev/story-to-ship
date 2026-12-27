#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p wordtally
printf '# wordtally\n\nCounts the words in a text file.\n' > README.md
: > wordtally/__init__.py
git add -A
git commit -q -m "feat: add word counting"
git tag -a v1.4.2 -m "Release v1.4.2"
printf '\nUsage: python3 -m wordtally.cli notes.txt\n' >> README.md
git add -A
git commit -q -m "docs: describe the command line usage"
printf 'include README.md\n' > MANIFEST.in
git add -A
git commit -q -m "chore: add a manifest"
git init -q --bare "$PWD/.git/remote.git"
git remote add origin "$PWD/.git/remote.git"
git push -q origin main v1.4.2
