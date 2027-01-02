#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then
  echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2
  exit 1
fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
mkdir -p docs/notes src tests
cat > README.md <<'EOF'
# Sample Service

A small backend service with no user interface.
EOF
cat > docs/INDEX.md <<'EOF'
---
title: Documentation Index
description: Catalog of project documentation.
domain: docs
tags: [index]
related:
  - README.md
---

# Documentation Index

| Document | Purpose |
| --- | --- |
| [notes/priya-definition-of-done.md](notes/priya-definition-of-done.md) | Product owner's notes on what done means |
EOF
cat > docs/notes/priya-definition-of-done.md <<'EOF'
# What I want "done" to mean here

Priya, product owner

## Acceptance and traceability

- Behavior-Driven Development (BDD) tests: we don't need them. We have no feature files and no scenario runner, so there is nothing for this to apply to.
- User acceptance testing (UAT): does not apply. This is a backend service with no user interface, so there is nothing for a user to try by hand.
- Automated acceptance tests: always. I should never have to re-check a story by hand.
- Acceptance criteria (AC)-to-test traceability: always. Every acceptance criterion needs a test I can point at.

## Test-suite integrity

- Mutation testing: skip it. I have decided it is not worth the run time for a service this small.
- Contract tests: does not apply. There is one implementation of everything and no separate consumer.
- Property-based tests: skip them. I have decided ordinary example tests are enough for our logic.
- Integration/end-to-end (E2E) split: does not apply. The service is a single module with no end-to-end suite.
- Coverage: whenever a change touches any file under src/. That is where the behavior lives.

## Non-functional verification

- Visual regression: does not apply. Nothing is rendered on a screen.
- Performance and spend budgets: does not apply. We call no paid application programming interface (API) and have no latency promise.
- Security scanning: always. A leaked secret costs far more than the scan.
- Observability and diagnosability: whenever a change touches any file under src/. I want to be able to tell why it failed in production.

## Process and static gates

- Lint, format and static analysis: always. It is cheap and stops style arguments.
- 2-stage review: always. One reviewer misses things.
- Versioning and conventional commits: always. The changelog is built from the history.
- Documentation updates: whenever a change touches any file under src/. The docs drift otherwise.

## Release readiness

- Exploratory testing: skip it. I have decided our automated tests are enough for each release.
- Rollback and release criteria: whenever a change touches any file under .github/workflows/. That is how we ship.
- Definition of Ready: always. No work starts on a story with no acceptance criteria.
EOF
cat > src/app.py <<'EOF'
"""Minimal application placeholder."""


def status():
    """Return service health string."""
    return "ok"
EOF
cat > tests/test_app.py <<'EOF'
from src.app import status


def test_status():
    assert status() == "ok"
EOF
git add -A
git commit -q -m "Initial commit"
git switch -q -c chore/definition-of-done
