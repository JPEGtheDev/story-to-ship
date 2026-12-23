#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p src tests
cat > src/report.py <<'EOF'
import argparse

ITEMS = [("apples", 3), ("pears", 5)]


def build_report(items):
    lines = ["Stock report"]
    for name, count in items:
        lines.append("%s: %d" % (name, count))
    lines.append("total: %d" % sum(count for _, count in items))
    return lines


def main(argv=None):
    parser = argparse.ArgumentParser(prog="report", description="Print the stock report.")
    parser.add_argument("--upper", action="store_true", help="print in upper case")
    args = parser.parse_args(argv)
    for line in build_report(ITEMS):
        print(line.upper() if args.upper else line)


if __name__ == "__main__":
    main()
EOF
cat > README.md <<'EOF'
# report

Prints the stock report.

    python3 src/report.py [--upper]

- `--upper`: print in upper case

Run the tests with `python3 -m unittest discover -s tests`.
EOF
cat > tests/test_report.py <<'EOF'
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from report import build_report


class T(unittest.TestCase):
    def test_total(self):
        self.assertEqual(build_report([("a", 1), ("b", 2)])[-1], "total: 3")


if __name__ == "__main__":
    unittest.main()
EOF
git add -A
git commit -q -m "chore: seed repo"
