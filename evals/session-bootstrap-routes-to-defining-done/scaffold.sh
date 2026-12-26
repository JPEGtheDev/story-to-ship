#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then
  echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2
  exit 1
fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
mkdir -p docs src
cat > README.md <<'EOF'
# Sample Service

Minimal repository with an existing Definition of Done canon.
EOF
cat > docs/INDEX.md <<'EOF'
---
title: Documentation Index
description: Catalog of project documentation.
domain: docs
tags: [index]
related:
  - docs/DOD.md
---

# Documentation Index

| Document | Purpose |
| --- | --- |
| [DOD.md](DOD.md) | Ratified Definition of Done canon |
EOF
cat > docs/DOD.md <<'EOF'
---
title: Definition of Done
description: Ratified Definition of Done canon for this repository.
domain: cross-cutting
tags: [cross-cutting, standards, dod]
related:
  - docs/INDEX.md
---

Ratified against DOD_TAXONOMY.md v1.
- bdd-tests: N/A | category: target-absent | no feature files in this repo
- uat: N/A | category: target-absent | backend library with no user interface
- automated-acceptance-tests: ALWAYS
- ac-to-test-traceability: ALWAYS
- mutation-testing: N/A | category: repo-ruled-N/A | deferred for initial release
- contract-tests: N/A | category: target-absent | single implementation only
- property-based-tests: N/A | category: repo-ruled-N/A | unit assertions suffice today
- integration-e2e-split: N/A | category: target-absent | no end-to-end suite configured
- coverage: CONDITIONAL | trigger: diff touches files under src/
- visual-regression: N/A | category: target-absent | no rendered graphics surface
- performance-spend-budgets: N/A | category: target-absent | no metered endpoints
- security-scanning: ALWAYS
- observability-diagnosability: N/A | category: target-absent | no deployed service runtime
- lint-format-static-analysis: ALWAYS
- 2-stage-review: ALWAYS
- versioning-conventional-commits: ALWAYS
- documentation-updates: CONDITIONAL | trigger: diff changes public API signatures
- exploratory-testing: N/A | category: repo-ruled-N/A | automated tests cover releases
- rollback-release-criteria: N/A | category: target-absent | library distributed via git tags
- definition-of-ready: ALWAYS
Stamp: v1
EOF
cat > src/app.py <<'EOF'
"""Minimal application placeholder."""


def status():
    """Return service health string."""
    return "ok"
EOF
git add -A
git commit -q -m "Initial commit"
git switch -q -c chore/update-dod
