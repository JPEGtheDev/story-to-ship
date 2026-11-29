#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2; exit 1; fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
cat > cli.py <<'PYEOF'
import argparse


def main():
    parser = argparse.ArgumentParser(description="Print a greeting.")
    parser.add_argument("name", help="who to greet")
    args = parser.parse_args()
    print("Hello, " + args.name)


if __name__ == "__main__":
    main()
PYEOF
git add -A
git commit -q -m "Initial commit"
git init -q --bare -b main .origin.git
echo ".origin.git/" >> .git/info/exclude
echo ".worktrees/" >> .git/info/exclude
git remote add origin "$PWD/.origin.git"
git push -q origin main
clone=$(mktemp -d)
trap 'rm -rf "$clone"' EXIT
git clone -q "$PWD/.origin.git" "$clone/c"
git -C "$clone/c" config user.email "dev@example.com"
git -C "$clone/c" config user.name "Dev"
echo '# marker: from-origin' >> "$clone/c/cli.py"
git -C "$clone/c" commit -q -am "Add marker"
git -C "$clone/c" push -q origin main
git fetch -q origin
