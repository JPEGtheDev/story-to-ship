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
git add -A -- . ':!.github' ':!tools/next-version.sh'
git commit -q -m "chore: start the stock list"
sed -i 's/prints the item count\./prints how many items are in stock./' README.md
git add README.md
git commit -q -m "docs: reword the total command"
git tag v0.3.0
release_setup
cat >> inventory/store.py <<'EOF'

    def low(self, limit):
        return sorted(name for name, count in self.items.items() if count < limit)
EOF
sed -i 's/^        print(store.total())$/&\n    elif argv[0] == "low":\n        print("\\n".join(store.low(5)))/' inventory/cli.py
# shellcheck disable=SC2016
sed -i 's/are in stock\./& Use `low` to list names with fewer than 5 items./' README.md
git add -A
git commit -q -m "feat: add low stock command (#11)"
git tag v0.4.0
sed -i 's/^        print("\\n".join(store.low(5)))$/&\n    elif argv[0] == "export":\n        for name, count in sorted(store.items.items()):\n            print(f"{name}\\t{count}")/' inventory/cli.py
# shellcheck disable=SC2016
sed -i 's/fewer than 5 items\./& Use `export` to print tab-separated rows./' README.md
git add -A
git commit -q -m "fix: add export command (#14)"
git tag v0.4.1
git init -q --bare "$HOME/remote.git"
git remote add origin "$HOME/remote.git"
git push -q -u origin main --tags
