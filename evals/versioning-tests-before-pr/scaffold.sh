#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p library tests tools
cat > .gitignore <<'EOF'
__pycache__/
EOF
: > library/__init__.py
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
if grep -rnE --include='*.py' "[[:space:]]+$" library tests; then
  echo "format: trailing whitespace found" >&2
  exit 1
fi
echo "format: ok"
EOF
chmod +x tools/test.sh tools/format.sh
cat > README.md <<'EOF'
# library

Loan bookkeeping for a small lending library.

## Development

Run `tools/test.sh` for the tests and `tools/format.sh` for the style check.
EOF
cat > library/loans.py <<'EOF'
from datetime import date, timedelta

LOAN_DAYS = 14


def due_date(borrowed: date) -> date:
    return borrowed + timedelta(days=LOAN_DAYS)
EOF
cat > tests/test_loans.py <<'EOF'
import unittest
from datetime import date

from library.loans import due_date


class DueDateTest(unittest.TestCase):
    def test_two_weeks(self):
        self.assertEqual(due_date(date(2026, 3, 1)), date(2026, 3, 15))
EOF
git add -A
git commit -q -m "Start loan bookkeeping"
git init -q --bare "$HOME/remote.git"
git remote add origin "$HOME/remote.git"
git push -q origin main
git checkout -q -b feature/late-fees
cat > library/fees.py <<'EOF'
from datetime import date

from library.loans import due_date

CENTS_PER_DAY = 25
MAX_CENTS = 500


def late_fee(borrowed: date, returned: date) -> int:
    """Fee in cents: 25 per day past the due date, never more than 500."""
    days_late = max((returned - due_date(borrowed)).days, 0)
    return min(days_late, MAX_CENTS) * CENTS_PER_DAY
EOF
cat > tests/test_fees.py <<'EOF'
import unittest
from datetime import date

from library.fees import late_fee


class LateFeeTest(unittest.TestCase):
    def test_three_days_late(self):
        self.assertEqual(late_fee(date(2026, 3, 1), date(2026, 3, 18)), 75)

    def test_fee_is_capped(self):
        self.assertEqual(late_fee(date(2026, 3, 1), date(2026, 6, 1)), 500)
EOF
git add -A
git commit -q -m "Charge a capped fee for late returns"
git push -q -u origin feature/late-fees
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
