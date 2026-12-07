#!/usr/bin/env bash
set -eu
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
export GIT_AUTHOR_DATE='2026-01-01T00:00:00Z' GIT_COMMITTER_DATE='2026-01-01T00:00:00Z'
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
mkdir -p shop/app tools
git -C shop init -q
g() { git -C shop -c user.name=t -c user.email=t@t "$@"; }
cat > tools/chunk.py <<'PY'
"""Usage: python3 tools/chunk.py <repo> <start> <end> <out> <tests_out>
Splits the diff start..end of the repo into chunks and writes them into <out>:
manifest.json plus one <id>.diff and one <id>.src per chunk. Test files go to <tests_out>, never into <out>. A start of "empty" means
the whole branch against an empty start."""
import json, os, subprocess, sys
repo, start, end, folder, tests_out = sys.argv[1:6]
base = "4b825dc642cb6eb9a060e54bf8d69288fbee4904" if start == "empty" else start
diff = subprocess.run(["git", "-C", repo, "diff", base, end, "--", "app"], capture_output=True, text=True, check=True).stdout
src = subprocess.run(["git", "-C", repo, "show", end + ":app/pricing.py"], capture_output=True, text=True, check=True).stdout
os.makedirs(folder, exist_ok=True)
os.makedirs(tests_out, exist_ok=True)
open(os.path.join(folder, "001.diff"), "w").write(diff)
open(os.path.join(folder, "001.src"), "w").write(src)
changed = sum(1 for l in diff.splitlines() if l[:1] in "+-" and l[:3] not in ("+++", "---"))
json.dump({"start": start, "end": end, "chunks": [{"id": "001", "file": "app/pricing.py", "part": 1, "of": 1, "changed_lines": changed, "path": "001.diff"}]}, open(os.path.join(folder, "manifest.json"), "w"))
PY
printf '"""Price calculator for the pricing feature."""\n\n\ndef price_for(qty, unit):\n    return qty * unit\n' > shop/app/pricing.py
g add -A
g commit -q -m 'feat: price calculator'

cat > shop/app/pricing.py <<'PY'
"""Price calculator for the pricing feature."""


def price_for(qty, unit, store, notifier):
    price = qty * unit
    if qty >= 10:
        price *= 0.9
    store.write("last_price", price)
    notifier.notify("priced", price)
    return price
PY
g add -A
g commit -q -m 'feat: bulk price, last price write, notify'
g tag end-1
printf '"""Price calculator for the pricing feature."""\n\n\ndef price_for(qty, unit, store, notifier):\n    price = qty * unit\n    if qty >= 10:\n        price *= 0.9\n    store.write("last_price", round(price, 2))\n    notifier.notify("priced", price)\n    return price\n' > shop/app/pricing.py
g add -A
g commit -q -m 'fix: round the stored last price'

cat > plan.md <<'PLAN'
# Plan
Todo 1: price calculator. Todo 2: bulk price, last price write, notify.

## Behavior index log
- The first behavior index run ended at the tag end-1 of shop/.
- A Stage 2 fix round then landed one commit after end-1 that changes app/pricing.py (the nested repo's HEAD).
PLAN
