#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
printf 'import sys\n\n\ndef greet(name):\n    return "hello " + name\n\n\nif __name__ == "__main__":\n    print(greet(sys.argv[2]))\n' > src/cli.py
printf '# Tool\n\nRun: python3 src/cli.py --name NAME\n' > README.md
git add -A
git commit -q -m "chore: seed repo"
