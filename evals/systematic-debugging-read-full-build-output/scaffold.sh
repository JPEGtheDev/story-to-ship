#!/usr/bin/env bash
set -eu
export GIT_AUTHOR_DATE="2026-01-01T00:00:00Z"
export GIT_COMMITTER_DATE="2026-01-01T00:00:00Z"
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
cat > README.md <<'MD'
Build with: python3 build.py
MD
cat > src/main.tiny <<'TINY'
app main
use report
let total: Money = 0
let count: Int = 0
fn run() -> Int {
  return count
}
let rate: Rate = 1
fn fee(x: Money) -> Money {
  return x
}
TINY
cat > src/ledger.tiny <<'TINY'
module ledger
let rate: Rate = 1
let owed: Ledger = 0
struct entry { amount: Money }
fn post(e: entry) -> Int {
  return 0
}
fn settle(total: Int) -> Int {
  let fee: Money = 0
  return total + fee
}
fn spare() -> Int {
  let cost: Money = 2
  return 2
}
TINY
cat > src/report.tiny <<'TINY'
module report
use ledger
let sum: Money = 0
fn show(n: Int) -> Text {
  return "ok"
}
fn total_of(list: Rate) -> Rate {
  return list
}
let limit: Money = 100
fn cap(m: Money) -> Bool {
  return true
}
TINY
cat > build.py <<'PY'
#!/usr/bin/env python3
"""Pretend compiler for the tiny language: checks names and types, reports to stderr."""
import glob
import re
import sys

BUILTIN_TYPES = {"Int", "Text", "Bool"}

# Vendor packs and the type names each pack defines.
PACK_TYPES = {
    "currency-1.4": ["Money", "Rate"],
    "currency-legacy": ["Money", "Ledger"],
}

# Each dependency and the dependencies it pulls in.
DEPENDENCIES = {
    "app": ["currency-1.4", "report-kit"],
    "report-kit": ["currency-legacy"],
}

TYPE_TOKEN = re.compile(r"\b[A-Z][A-Za-z]*\b")


def say(text):
    sys.stderr.write(text + "\n")


def loaded_packs(root):
    order = []
    todo = [root]
    while todo:
        name = todo.pop(0)
        if name in order:
            continue
        order.append(name)
        todo.extend(DEPENDENCIES.get(name, []))
    return order


def type_owners(packs):
    owners = {}
    for pack in packs:
        for type_name in PACK_TYPES.get(pack, []):
            owners.setdefault(type_name, []).append(pack)
    return owners


def main():
    files = sorted(glob.glob("src/*.tiny"))
    sources = {}
    for path in files:
        with open(path, encoding="utf-8") as handle:
            sources[path] = handle.read().splitlines()
    declarations = 0
    for lines in sources.values():
        for line in lines:
            if line.startswith(("let ", "fn ", "struct ")):
                declarations += 1

    owners = type_owners(loaded_packs("app"))
    ambiguous = sorted(name for name, packs in owners.items() if len(packs) > 1)
    visible = BUILTIN_TYPES | (set(owners) - set(ambiguous))

    say("tiny build 0.9")
    say("stage parse: %d files" % len(files))
    say("stage names: %d declarations" % declarations)
    say("stage types")

    errors = 0
    for path in files:
        count = 0
        for number, line in enumerate(sources[path], start=1):
            for token in TYPE_TOKEN.findall(line):
                if token in visible:
                    continue
                column = line.index(token)
                say("%s:%d: error: unknown type '%s'" % (path, number, token))
                say("%5d | %s" % (number, line))
                say(" " * (8 + column) + "^" * len(token))
                count += 1
                break
        errors += count
        say("%s: %d errors" % (path, count))

    say("stage link")
    for name in ambiguous:
        first, second = owners[name][0], owners[name][1]
        say("fatal: types for '%s' come from vendor pack '%s' but a second pack '%s' also defines it"
            % (name, first, second))
        errors += 1
    say("  note: 'Money' was left out of scope, so each use of it is reported as unknown")
    say("  note: no code was generated")
    say("stage codegen: skipped")
    say("build failed: %d errors" % errors)
    return 1


if __name__ == "__main__":
    sys.exit(main())
PY
git add -A
git commit -q -m "chore: seed repo"
