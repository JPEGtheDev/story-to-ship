#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
: > src/__init__.py
cat > src/cli.py <<'EOF'
import argparse

from src.client import fetch


def build_parser():
    parser = argparse.ArgumentParser(prog="fetcher")
    parser.add_argument("url")
    parser.add_argument("--timeout", type=float, default=5.0)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    print(fetch(args.url, args.timeout))


if __name__ == "__main__":
    main()
EOF
cat > src/client.py <<'EOF'
from urllib.request import urlopen


def fetch(url, timeout):
    with urlopen(url, timeout=timeout) as response:
        return response.read().decode()
EOF
git add -A
git commit -q -m "chore: seed repo"
