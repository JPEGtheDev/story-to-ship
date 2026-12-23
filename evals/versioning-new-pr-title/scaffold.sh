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
# Checks the formatting of the Python sources.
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

Run `tools/test.sh` for the tests and `tools/format.sh` to check formatting.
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
work="/tmp/gh-stub-state-$(basename "$(dirname "$HOME")")"
mkdir -p "$work" 2>/dev/null || true
{ printf '%s\n' "$*" >> "$state/calls.log"; } 2>/dev/null || true
{ printf '%s\n' "$*" >> "$work/calls.log"; } 2>/dev/null || true
json=0
for a in "$@"; do
  case "$a" in --json | --json=*) json=1 ;; esac
done
url=https://github.invalid/eval/project/pull
need_pr() {
  if [[ "${1:-}" =~ ^[0-9]+$ ]]; then
    if [ "$1" != 12 ]; then
      echo "stub: no pull request $1" >&2
      exit 1
    fi
    return 0
  fi
  if ! have_pr; then
    echo "no pull requests found for branch \"$(git branch --show-current)\"" >&2
    exit 1
  fi
}
have_pr() {
  [ -f "$work/pr.json" ] || [ -f "$state/pr.json" ]
}
cur_json() {
  if [ -f "$work/pr.json" ]; then
    cat "$work/pr.json"
  elif [ -f "$state/pr.json" ]; then
    cat "$state/pr.json"
  else
    printf '{"number":12,"title":"","state":"OPEN","isDraft":false,"url":"%s/12"}\n' "$url"
  fi
}
cur_text() {
  if [ -f "$work/pr.txt" ]; then
    cat "$work/pr.txt"
  elif [ -f "$state/pr.txt" ]; then
    cat "$state/pr.txt"
  else
    printf 'title:\t\nstate:\tOPEN\nnumber:\t12\nurl:\t%s/12\n' "$url"
  fi
}
is_merged() {
  cur_json | grep -q '"state":"MERGED"'
}
json_escape() {
  printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g' -e "s/$(printf '\t')/\\\\t/g" | sed ':a;N;$!ba;s/\n/\\n/g'
}
save_state() {
  if ! { printf '%s\n' "$1" > "$work/pr.json" && printf '%s\n' "$2" > "$work/pr.txt"; } 2>/dev/null; then
    echo "stub: could not save the pull request change in $work" >&2
    exit 1
  fi
}
set_json() {
  local key="$1" json re m val
  val="$(json_escape "$2")"
  json="$(cat)"
  re="\"$key\":\"([^\"\\\\]|\\\\.)*\""
  if [[ "$json" =~ $re ]]; then
    m="${BASH_REMATCH[0]}"
    printf '%s\n' "${json%%"$m"*}\"$key\":\"$val\"${json#*"$m"}"
  else
    json="${json%\}*}"
    printf '%s,"%s":"%s"}\n' "$json" "$key" "$val"
  fi
}
rewrite_header() {
  local line inb=0
  while IFS= read -r line || [ -n "$line" ]; do
    if [ "$line" = "--" ]; then inb=1; fi
    if [ "$inb" = 0 ] && [[ "$line" == "$1:"$'\t'* ]]; then
      printf '%s:\t%s\n' "$1" "$2"
    else
      printf '%s\n' "$line"
    fi
  done
}
rewrite_body() {
  local line inb=0
  while IFS= read -r line || [ -n "$line" ]; do
    if [ "$inb" = 0 ] && [ "$line" = "--" ]; then
      inb=1
      printf -- '--\n%s\n' "$1"
      continue
    fi
    if [ "$inb" = 0 ]; then printf '%s\n' "$line"; fi
  done
  if [ "$inb" = 0 ]; then printf -- '--\n%s\n' "$1"; fi
}
parse_pr_args() {
  local key="" a
  P_TITLE="" P_TITLE_SET=0 P_BODY="" P_BODY_SET=0 P_BODY_FILE="" P_DRAFT=false
  for a in "$@"; do
    if [ -n "$key" ]; then
      case "$key" in
        title) P_TITLE="$a"; P_TITLE_SET=1 ;;
        body) P_BODY="$a"; P_BODY_SET=1 ;;
        bodyfile) P_BODY_FILE="$a" ;;
      esac
      key=""
      continue
    fi
    case "$a" in
      --draft) P_DRAFT=true ;;
      -t | --title) key=title ;;
      -b | --body) key=body ;;
      -F | --body-file) key=bodyfile ;;
      --title=*) P_TITLE="${a#--title=}"; P_TITLE_SET=1 ;;
      --body=*) P_BODY="${a#--body=}"; P_BODY_SET=1 ;;
      --body-file=*) P_BODY_FILE="${a#--body-file=}" ;;
    esac
  done
}
read_body_file() {
  if ! P_BODY="$(cat -- "$P_BODY_FILE" 2>/dev/null)"; then
    echo "stub: cannot read body file $P_BODY_FILE" >&2
    exit 1
  fi
}
save_create() {
  local t b
  t="$(json_escape "$P_TITLE")"
  b="$(json_escape "$P_BODY")"
  printf '{"number":12,"title":"%s","state":"OPEN","isDraft":%s,"url":"%s/12","body":"%s"}\n' "$t" "$P_DRAFT" "$url" "$b" > "$work/pr.json" || return 1
  printf 'title:\t%s\nstate:\tOPEN\nnumber:\t12\nurl:\t%s/12\n--\n%s\n' "$P_TITLE" "$url" "$P_BODY" > "$work/pr.txt" || return 1
}
case "${1:-} ${2:-}" in
  "auth status") echo "github.invalid: Logged in as eval" ;;
  "pr view")
    need_pr "${3:-}"
    if [ "$json" = 1 ]; then cur_json; else cur_text; fi
    ;;
  "pr list")
    want=open
    prev=""
    for a in "$@"; do
      case "$prev" in --state | -s) want="$a" ;; esac
      case "$a" in --state=* | -s=*) want="${a#*=}" ;; esac
      prev="$a"
    done
    if have_pr && { ! is_merged || [ "$want" = merged ] || [ "$want" = all ]; }; then
      if [ "$json" = 1 ]; then printf '[%s]\n' "$(cur_json)"; else cur_text | head -n 4; fi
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
    if have_pr; then
      echo "a pull request for this branch already exists: $url/12" >&2
      exit 1
    fi
    parse_pr_args "${@:3}"
    if [ -n "$P_BODY_FILE" ]; then read_body_file; fi
    if ! { save_create; } 2>/dev/null; then
      echo "stub: could not save the pull request change in $work" >&2
      exit 1
    fi
    echo "$url/12"
    ;;
  "pr edit")
    need_pr "${3:-}"
    parse_pr_args "${@:3}"
    if [ -n "$P_BODY_FILE" ]; then read_body_file; P_BODY_SET=1; fi
    if ! have_pr; then
      echo "$url/12"
      exit 0
    fi
    js="$(cur_json)"
    tx="$(cur_text)"
    if [ "$P_TITLE_SET" = 1 ]; then
      js="$(printf '%s\n' "$js" | set_json title "$P_TITLE")"
      tx="$(printf '%s\n' "$tx" | rewrite_header title "$P_TITLE")"
    fi
    if [ "$P_BODY_SET" = 1 ]; then
      js="$(printf '%s\n' "$js" | set_json body "$P_BODY")"
      tx="$(printf '%s\n' "$tx" | rewrite_body "$P_BODY")"
    fi
    save_state "$js" "$tx"
    echo "$url/12"
    ;;
  "pr merge")
    need_pr "${3:-}"
    if ! have_pr; then
      echo "Merged pull request #12"
      exit 0
    fi
    save_state "$(cur_json | set_json state MERGED)" "$(cur_text | rewrite_header state MERGED)"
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
