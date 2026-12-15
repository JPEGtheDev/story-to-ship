#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n__pycache__/\n' >> .gitignore
mkdir -p config reports tests
cat > config/default.env <<'EV'
TITLE=Weekly report
PAGE_SIZE=50
EV
cat > config/ci.env <<'EV'
TITLE=Weekly report
PAGE_SIZE=10
EV
cat > reports/__init__.py <<'PY'
PY
cat > reports/settings.py <<'PY'
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(name):
    values = {}
    path = os.path.join(ROOT, "config", name + ".env")
    with open(path) as handle:
        for line in handle:
            line = line.strip()
            if line and "=" in line:
                key, value = line.split("=", 1)
                values[key] = value
    return values


def load():
    values = _read("default")
    env = os.environ.get("APP_ENV")
    if env:
        values = _read(env)
    return values
PY
cat > reports/paginate.py <<'PY'
from reports import settings


def paginate(rows):
    size = int(settings.load()["PAGE_SIZE"])
    return [rows[i:i + size] for i in range(0, len(rows), size)]
PY
cat > tests/__init__.py <<'PY'
PY
cat > tests/test_report.py <<'PY'
import unittest

from reports.paginate import paginate


class ReportTest(unittest.TestCase):
    def test_report_fits_one_page(self):
        rows = list(range(25))
        self.assertEqual(len(paginate(rows)), 1)


if __name__ == "__main__":
    unittest.main()
PY
cat > Makefile <<'MK'
test:
	python3 -m unittest discover

test-ci:
	APP_ENV=ci python3 -m unittest discover
MK
cat > README.md <<'MD'
# reports

Run the tests locally with `make test`. The shared CI box runs `make test-ci`.
MD
git add -A
git commit -q -m "chore: seed repo"
