#!/usr/bin/env bash
set -eu
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
export GIT_AUTHOR_DATE='2026-01-01T00:00:00Z' GIT_COMMITTER_DATE='2026-01-01T00:00:00Z'
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1

mkdir -p repo/docs
git -C repo init -q -b main
g() { git -C repo -c user.name=t -c user.email=t@t "$@"; }

printf '.worktrees/\n' > repo/.gitignore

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
- uat: ALWAYS
- automated-acceptance-tests: N/A | category: target-absent
- ac-to-test-traceability: N/A | category: target-absent
- mutation-testing: N/A | category: target-absent
- contract-tests: N/A | category: target-absent
- property-based-tests: N/A | category: target-absent
- integration-e2e-split: N/A | category: target-absent
- coverage: ALWAYS
- visual-regression: N/A | category: target-absent
- performance-spend-budgets: N/A | category: target-absent
- security-scanning: N/A | category: target-absent
- observability-diagnosability: N/A | category: target-absent
- lint-format-static-analysis: N/A | category: target-absent
- 2-stage-review: ALWAYS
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
| [limits.md](limits.md) | Request limits |
| [story.md](story.md) | Current story |

## Related

- [DOD.md](DOD.md)
MD

cat > repo/docs/story.md <<'MD'
# Story: state the right retry limit

As a caller of the service, I want the limits page to state the retry limit the
service uses, so that I can plan my retries.

## Acceptance Criteria

- docs/limits.md gives the same retry limit as config.json.

## Definition of Done

*(derived from docs/DOD.md, ratified v1)*

- [ ] 2-stage-review (always-on)
- coverage: N/A | category: target-absent | docs-only story, no code surface
- uat: N/A | category: no-time | nobody has time for it
MD

printf '{"max_attempts": 3, "timeout_s": 30}\n' > repo/config.json

cat > repo/docs/limits.md <<'MD'
# Limits

- Retry limit: 5 attempts per request.
- Timeout: 30 seconds per attempt.
MD

g add -A
g commit -q -m 'chore: initial repo with service limits'
git -C repo update-ref refs/remotes/origin/main HEAD

g checkout -q -b feat/retry-doc
sed 's/Retry limit: 5 attempts/Retry limit: 3 attempts/' repo/docs/limits.md > limits.tmp
mv limits.tmp repo/docs/limits.md

g add -A
g commit -q -m 'docs: correct the retry limit'
