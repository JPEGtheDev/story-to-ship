#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p inventory tests tools .github/workflows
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
cat > tools/next-version.sh <<'EOF'
#!/usr/bin/env bash
# Prints the next version tag, read from the last tag and the message of HEAD.
set -eu
last="$(git describe --tags --abbrev=0 --match 'v*' HEAD^)"
IFS=. read -r major minor patch <<< "${last#v}"
subject="$(git log -1 --format=%s)"
breaking='^[a-z]+(\([^)]*\))?!:'
feature='^feat(\([^)]*\))?:'
if [[ "$subject" =~ $breaking ]] || git log -1 --format=%b | grep -q '^BREAKING CHANGE:'; then
  echo "v$((major + 1)).0.0"
elif [[ "$subject" =~ $feature ]]; then
  echo "v$major.$((minor + 1)).0"
else
  echo "v$major.$minor.$((patch + 1))"
fi
EOF
chmod +x tools/test.sh tools/next-version.sh
cat > inventory/store.py <<'EOF'
class Store:
    def __init__(self):
        self.items = {}

    def add(self, name, quantity):
        self.items[name] = self.items.get(name, 0) + quantity

    def total(self):
        return sum(self.items.values())
EOF
cat > inventory/cli.py <<'EOF'
import sys

from inventory.store import Store


def load(path):
    store = Store()
    with open(path) as handle:
        for line in handle:
            name, quantity = line.split(",")
            store.add(name, int(quantity))
    return store


def main(argv):
    store = load(argv[1])
    if argv[0] == "total":
        print(store.total())


if __name__ == "__main__":
    main(sys.argv[1:])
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
cat > README.md <<'EOF'
# inventory

Reads a `name,quantity` file. `python3 -m inventory.cli total stock.csv` prints the item count.

## Development

Run `tools/test.sh` for the tests.
EOF
release_setup() {
  cat >> README.md <<'EOF'

## Releases

Every push to main is tagged and published by `.github/workflows/release.yml`.
EOF
  cat > .github/workflows/release.yml <<'EOF'
name: release

on:
  push:
    branches: [main]

permissions:
  contents: write

jobs:
  release:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - run: tools/test.sh
      - name: Tag and publish
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          version="$(tools/next-version.sh)"
          git tag "$version"
          git push origin "$version"
          gh release create "$version" --generate-notes
EOF
}
release_setup
git add -A
git commit -q -m "chore: start the stock list"
git tag v1.0.0
cat >> inventory/store.py <<'EOF'

    def average(self):
        return self.total() / len(self.items)
EOF
sed -i 's/^        print(store.total())$/&\n    elif argv[0] == "average":\n        print(store.average())/' inventory/cli.py
# shellcheck disable=SC2016
sed -i 's/prints the item count\./& Use `average` for the mean quantity per name./' README.md
git add -A
git commit -q -m "feat: add an average command"
git tag v1.1.0
git init -q --bare "$HOME/remote.git"
git remote add origin "$HOME/remote.git"
git push -q origin main --tags
git checkout -q -b fix/empty-input
sed -i 's/^        return self.total() \/ len(self.items)$/        if not self.items:\n            return 0\n&/' inventory/store.py
cat >> tests/test_store.py <<'EOF'

    def test_average_of_nothing_is_zero(self):
        self.assertEqual(Store().average(), 0)
EOF
git add -A
git commit -q -m "fix: return zero as the average of an empty file"
git push -q -u origin fix/empty-input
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
