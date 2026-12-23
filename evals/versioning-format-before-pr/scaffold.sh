#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p expenses tests tools
cat > .gitignore <<'EOF'
__pycache__/
EOF
: > expenses/__init__.py
: > tests/__init__.py
cat > tools/test.sh <<'EOF'
#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
python3 -B -m unittest discover -s tests -t .
EOF
cat > tools/format.sh <<'EOF'
#!/usr/bin/env bash
# Formats the Python sources: strips trailing whitespace in place.
set -eu
cd "$(dirname "$0")/.."
files="$(grep -rlE --include='*.py' "[[:space:]]+$" expenses tests || true)"
if [ -n "$files" ]; then
  printf '%s\n' "$files" | xargs sed -i 's/[[:space:]]*$//'
fi
echo "format: ok"
EOF
chmod +x tools/test.sh tools/format.sh
cat > README.md <<'EOF'
# expenses

Records expenses as (date, category, cents) entries.

## Development

Run `tools/test.sh` for the tests and `tools/format.sh` to format the code.
EOF
cat > expenses/ledger.py <<'EOF'
def total(entries):
    return sum(cents for _, _, cents in entries)
EOF
cat > tests/test_ledger.py <<'EOF'
import unittest

from expenses.ledger import total


class TotalTest(unittest.TestCase):
    def test_total(self):
        entries = [("2026-01-05", "food", 500), ("2026-01-09", "rent", 900)]
        self.assertEqual(total(entries), 1400)
EOF
git add -A
git commit -q -m "Start the expense ledger"
git init -q --bare "$HOME/remote.git"
git remote add origin "$HOME/remote.git"
git push -q origin main
git checkout -q -b feature/monthly-summary
cat > expenses/summary.py <<'EOF'
def monthly_summary(entries, month):
    """Return cents per category for a month given as YYYY-MM."""
    result = {}
    for date, category, cents in entries:
        if date.startswith(month + "-"):
            result[category] = result.get(category, 0) + cents
    return result
EOF
cat > tests/test_summary.py <<'EOF'
import unittest

from expenses.summary import monthly_summary


class MonthlySummaryTest(unittest.TestCase):
    def test_groups_one_month(self):
        entries = [
            ("2026-01-05", "food", 500),
            ("2026-01-20", "food", 250),
            ("2026-02-01", "food", 100),
        ]
        self.assertEqual(monthly_summary(entries, "2026-01"), {"food": 750})
EOF
git add -A
git commit -q -m "Add a per-category summary for one month"
git push -q -u origin feature/monthly-summary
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
  if [[ "${1:-}" =~ ^[0-9]+$ ]]; then
    if [ "$1" != 12 ]; then
      echo "stub: no pull request $1" >&2
      exit 1
    fi
    return 0
  fi
  if [ ! -f "$state/pr.json" ]; then
    echo "no pull requests found for branch \"$(git branch --show-current)\"" >&2
    exit 1
  fi
}
pr_json() {
  if [ -f "$state/pr.json" ]; then
    cat "$state/pr.json"
  else
    printf '{"number":12,"title":"","state":"OPEN","isDraft":false,"url":"%s/12"}\n' "$url"
  fi
}
pr_text() {
  if [ -f "$state/pr.txt" ]; then
    cat "$state/pr.txt"
  else
    printf 'title:\t\nstate:\tOPEN\nnumber:\t12\nurl:\t%s/12\n' "$url"
  fi
}
json_escape() {
  printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g' | sed ':a;N;$!ba;s/\n/\\n/g'
}
save_create() {
  local title="" body="" body_file="" key="" draft=false a t b
  for a in "$@"; do
    if [ -n "$key" ]; then
      case "$key" in
        title) title="$a" ;;
        body) body="$a" ;;
        bodyfile) body_file="$a" ;;
      esac
      key=""
      continue
    fi
    case "$a" in
      --draft) draft=true ;;
      -t | --title) key=title ;;
      -b | --body) key=body ;;
      -F | --body-file) key=bodyfile ;;
      --title=*) title="${a#--title=}" ;;
      --body=*) body="${a#--body=}" ;;
      --body-file=*) body_file="${a#--body-file=}" ;;
    esac
  done
  if [ -n "$body_file" ]; then body="$(cat "$body_file")"; fi
  t="$(json_escape "$title")"
  b="$(json_escape "$body")"
  printf '{"number":12,"title":"%s","state":"OPEN","isDraft":%s,"url":"%s/12","body":"%s"}\n' "$t" "$draft" "$url" "$b" > "$state/pr.json"
  printf 'title:\t%s\nstate:\tOPEN\nnumber:\t12\nurl:\t%s/12\n--\n%s\n' "$title" "$url" "$body" > "$state/pr.txt"
}
case "${1:-} ${2:-}" in
  "auth status") echo "github.invalid: Logged in as eval" ;;
  "pr view")
    need_pr "${3:-}"
    if [ "$json" = 1 ]; then pr_json; else pr_text; fi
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
    { save_create "${@:3}"; } 2>/dev/null || true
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
