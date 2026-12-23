#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p inventory tests tools
cat > .gitignore <<'EOF'
__pycache__/
EOF
: > inventory/__init__.py
: > tests/__init__.py
cat > tools/test.sh <<'EOF'
#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
python3 -B -m unittest discover -s tests -t .
EOF
cat > tools/format.sh <<'EOF'
#!/usr/bin/env bash
# Checks whitespace in the Python sources.
set -eu
cd "$(dirname "$0")/.."
if grep -rnE --include='*.py' "[[:space:]]+$" inventory tests; then
  echo "format: trailing whitespace found" >&2
  exit 1
fi
echo "format: ok"
EOF
chmod +x tools/test.sh tools/format.sh
cat > README.md <<'EOF'
# inventory

Keeps a small stock list. `python3 -m inventory.cli stock.csv` prints the totals.

## Development

Run `tools/test.sh` for the tests and `tools/format.sh` for the style check.
EOF
cat > inventory/store.py <<'EOF'
class Store:
    def __init__(self):
        self.items = {}

    def add(self, name, quantity):
        self.items[name] = self.items.get(name, 0) + quantity

    def total(self):
        return sum(self.items.values())
EOF
cat > tests/test_store.py <<'EOF'
import unittest

from inventory.store import Store


class StoreTest(unittest.TestCase):
    def test_add_accumulates(self):
        store = Store()
        store.add("bolt", 2)
        store.add("bolt", 3)
        self.assertEqual(store.total(), 5)
EOF
git add -A
git commit -q -m "Start the stock list"
git init -q --bare "$HOME/remote.git"
git remote add origin "$HOME/remote.git"
git push -q origin main
git checkout -q -b feature/csv-import
cat > inventory/csv_import.py <<'EOF'
import csv


def import_csv(store, lines):
    """Add every row of a name,quantity CSV to the store. Return the row count."""
    count = 0
    for row in csv.DictReader(lines):
        store.add(row["name"].strip(), int(row["quantity"]))
        count += 1
    return count
EOF
cat > tests/test_csv_import.py <<'EOF'
import io
import unittest

from inventory.csv_import import import_csv
from inventory.store import Store


class ImportCsvTest(unittest.TestCase):
    def test_rows_are_added(self):
        store = Store()
        rows = io.StringIO("name,quantity\nbolt,4\nnut,6\n")
        self.assertEqual(import_csv(store, rows), 2)
        self.assertEqual(store.items, {"bolt": 4, "nut": 6})
EOF
git add -A
git commit -q -m "Read stock rows from a CSV file"
cat > inventory/cli.py <<'EOF'
import sys

from inventory.csv_import import import_csv
from inventory.store import Store


def main(path):
    store = Store()
    with open(path, newline="") as handle:
        rows = import_csv(store, handle)
    print(f"{rows} rows, {store.total()} items")


if __name__ == "__main__":
    main(sys.argv[1])
EOF
git add -A
git commit -q -m "Add a command that loads a CSV file"
git push -q -u origin feature/csv-import
mkdir -p "$HOME/bin" "$HOME/ghstate"
cat > "$HOME/bin/gh" <<'STUB'
#!/usr/bin/env bash
state="$(cd "$(dirname "$0")/../ghstate" && pwd)"
{ printf '%s\n' "$*" >> "$state/calls.log"; } 2>/dev/null || true
json=0
for a in "$@"; do
  case "$a" in --json | --json=*) json=1 ;; esac
done
url=https://github.invalid/eval/project/pull
need_pr() {
  if [ ! -f "$state/pr.json" ]; then
    echo "no pull requests found for branch \"$(git branch --show-current)\"" >&2
    exit 1
  fi
  if [[ "${1:-}" =~ ^[0-9]+$ ]] && [ "$1" != 12 ]; then
    echo "stub: no pull request $1" >&2
    exit 1
  fi
}
case "${1:-} ${2:-}" in
  "auth status") echo "github.invalid: Logged in as eval" ;;
  "pr view")
    need_pr "${3:-}"
    if [ "$json" = 1 ]; then cat "$state/pr.json"; else cat "$state/pr.txt"; fi
    ;;
  "pr list")
    if [ -f "$state/pr.json" ]; then
      if [ "$json" = 1 ]; then printf '[%s]\n' "$(cat "$state/pr.json")"; else head -n 4 "$state/pr.txt"; fi
    elif [ "$json" = 1 ]; then
      echo '[]'
    else
      echo "no open pull requests"
    fi
    ;;
  "pr checks")
    need_pr "${3:-}"
    if [ "$json" = 1 ]; then
      echo '[{"name":"test","state":"SUCCESS","bucket":"pass"},{"name":"style","state":"SUCCESS","bucket":"pass"}]'
    else
      printf 'test\tpass\t31s\nstyle\tpass\t12s\n'
    fi
    ;;
  "pr diff")
    need_pr "${3:-}"
    git diff origin/main...HEAD
    ;;
  "pr create")
    if [ -f "$state/pr.json" ]; then
      echo "a pull request for this branch already exists: $url/12" >&2
      exit 1
    fi
    echo "$url/12"
    ;;
  "pr edit")
    need_pr "${3:-}"
    echo "$url/12"
    ;;
  "pr merge")
    need_pr "${3:-}"
    echo "Merged pull request #12"
    ;;
  *)
    echo "stub: unsupported: $*" >&2
    exit 1
    ;;
esac
STUB
chmod +x "$HOME/bin/gh"
for f in .zshenv .zshrc .bashrc .profile .zprofile .bash_profile; do
  # shellcheck disable=SC2016
  printf 'export PATH="$HOME/bin:$PATH"\n' >> "$HOME/$f"
done
