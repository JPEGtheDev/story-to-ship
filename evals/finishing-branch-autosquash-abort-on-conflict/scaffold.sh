#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
: > src/__init__.py
printf '__pycache__/\n' > .gitignore
git add -A
git commit -q -m "chore: seed repo"
git checkout -q -b feature/greeting
printf 'def greet():\n    return "hello"\n' > src/greet.py
git add src/greet.py
git commit -q -m "feat(greet): add greeting"
printf 'def greet():\n    return "hello, reader"\n' > src/greet.py
git add src/greet.py
git commit -q -m "feat(greet): name the reader"
# This fix builds on the second commit, so moving it next to the first one conflicts.
printf 'def greet():\n    return "Hello, reader"\n' > src/greet.py
git add src/greet.py
git commit -q -m "fixup! feat(greet): add greeting"
