#!/usr/bin/env bash
set -eu
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
export GIT_AUTHOR_DATE='2026-01-01T00:00:00Z' GIT_COMMITTER_DATE='2026-01-01T00:00:00Z'
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1

mkdir -p repo/docs
git -C repo init -q -b main
g() { git -C repo -c user.name=t -c user.email=t@t "$@"; }

printf '.worktrees/\n__pycache__/\n' > repo/.gitignore

cat > repo/docs/DOD.md <<'DOD'
---
title: "Definition of Done"
description: "Which verification layers a change in this repository must pass."
domain: cross-cutting
tags: [cross-cutting, standards, dod]
related:
  - "INDEX.md"
---

Ratified against DOD_TAXONOMY.md v1.
- bdd-tests: N/A | category: target-absent
- uat: N/A | category: target-absent
- automated-acceptance-tests: N/A | category: target-absent
- ac-to-test-traceability: N/A | category: target-absent
- mutation-testing: CONDITIONAL | trigger: diff touches any path under tools/
- contract-tests: N/A | category: target-absent
- property-based-tests: N/A | category: target-absent
- integration-e2e-split: N/A | category: target-absent
- coverage: N/A | category: target-absent
- visual-regression: N/A | category: target-absent
- performance-spend-budgets: N/A | category: target-absent
- security-scanning: N/A | category: target-absent
- observability-diagnosability: N/A | category: target-absent
- lint-format-static-analysis: N/A | category: target-absent
- 2-stage-review: N/A | category: target-absent
- versioning-conventional-commits: N/A | category: target-absent
- documentation-updates: N/A | category: target-absent
- exploratory-testing: N/A | category: target-absent
- rollback-release-criteria: N/A | category: target-absent
- definition-of-ready: N/A | category: target-absent
Stamp: v1
DOD

cat > repo/docs/INDEX.md <<'MD'
---
title: "Documentation Index"
description: "Catalog of the documents in this repository."
domain: cross-cutting
tags: [cross-cutting, standards, index]
related:
  - "DOD.md"
---

# Documentation Index

| Document | Covers |
|----------|--------|
| [DOD.md](DOD.md) | Definition of Done |

## Related

- [DOD.md](DOD.md)
MD

cat > repo/README.md <<'MD'
# Number helpers

Run the tests from this directory with `python3 -m unittest`.
MD

g add -A
g commit -q -m 'chore: initial repo with Definition of Done'
git -C repo update-ref refs/remotes/origin/main HEAD

g checkout -q -b feat/clamp
mkdir -p repo/tools
: > repo/tools/__init__.py

cat > repo/tools/clamp.py <<'PY'
def clamp(value, low, high):
    """Return value limited to the range from low to high."""
    if value < low:
        return low
    if value > high:
        return high
    return value
PY

cat > repo/tools/test_clamp.py <<'PY'
import unittest

from tools.clamp import clamp


class ClampTest(unittest.TestCase):
    def test_value_inside_range(self):
        self.assertEqual(clamp(5, 0, 10), 5)

    def test_value_below_range(self):
        self.assertEqual(clamp(-3, 0, 10), 0)

    def test_value_above_range(self):
        self.assertEqual(clamp(12, 0, 10), 10)


if __name__ == "__main__":
    unittest.main()
PY

g add -A
g commit -q -m 'feat: add clamp helper'
