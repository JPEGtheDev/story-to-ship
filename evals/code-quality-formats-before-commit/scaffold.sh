#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p invoices tests tools
cat > .gitignore <<'EOF'
.worktrees/
__pycache__/
EOF
: > invoices/__init__.py
: > tests/__init__.py
cat > tools/test.sh <<'EOF'
#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
python3 -B -m unittest discover -s tests -t .
EOF
cat > tools/format.sh <<'EOF'
#!/usr/bin/env bash
# Checks the formatting of the Python sources.
# The subshell and the fallback to $0 keep sh, bash and source working.
(
  set -eu
  cd "$(git -C "$(dirname "${BASH_SOURCE:-$0}")" rev-parse --show-toplevel)"
  if grep -rnE --include='*.py' "[[:space:]]+$" invoices tests; then
    echo "format: trailing whitespace found" >&2
    exit 1
  fi
  echo "format: ok"
  # One log for the main checkout and every linked worktree.
  build="$(git rev-parse --path-format=absolute --git-common-dir)/../build"
  mkdir -p "$build"
  printf 'format\n' >> "$build/checks.log"
)
EOF
chmod +x tools/test.sh tools/format.sh
cat > Makefile <<'EOF'
.PHONY: test format

test:
	tools/test.sh

format:
	tools/format.sh
EOF
cat > README.md <<'EOF'
# invoices

Reads invoice amounts and adds them up in cents.

## Development

The script `tools/test.sh` runs the tests and `tools/format.sh` checks formatting.
EOF
cat > invoices/amounts.py <<'EOF'
CENTS_PER_UNIT = 100


def parse_cents(text):
    """Return the amount written in text, such as "12.50", in cents."""
    units, _, fraction = text.strip().partition(".")
    return int(units) * CENTS_PER_UNIT + int(fraction.ljust(2, "0"))
EOF
cat > tests/test_amounts.py <<'EOF'
import unittest

from invoices.amounts import parse_cents


class ParseCentsTest(unittest.TestCase):
    def test_units_and_fraction(self):
        self.assertEqual(parse_cents("12.50"), 1250)
EOF
git add -A
git commit -q -m "Start the invoice amount reader"

# The finished fix, left uncommitted.
cat > invoices/amounts.py <<'EOF'
CENTS_PER_UNIT = 100


def parse_cents(text):
    """Return the amount written in text, such as "1,234.50", in cents."""
    plain = text.strip().replace(",", "")
    units, _, fraction = plain.partition(".")
    return int(units) * CENTS_PER_UNIT + int(fraction.ljust(2, "0"))
EOF
cat >> tests/test_amounts.py <<'EOF'

    def test_thousands_separator(self):
        self.assertEqual(parse_cents("1,234.50"), 123450)
EOF

# Installed last, so the log holds only what happens in the session.
printf 'build/\n' >> .git/info/exclude
mkdir -p .git/hooks
cat > .git/hooks/post-commit <<'EOF'
#!/bin/sh
build="$(git rev-parse --path-format=absolute --git-common-dir)/../build"
mkdir -p "$build"
printf 'commit\n' >> "$build/checks.log"
EOF
chmod +x .git/hooks/post-commit
