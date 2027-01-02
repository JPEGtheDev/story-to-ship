---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests that the written Definition of Done follows the expected file shape and keeps every ruling the owner approved.
tags: [defining-done]
---

I'm the product owner of this repository. Below is the summary you showed me of our Definition of Done, one ruling for each layer. Where a layer doesn't apply, that is not applicable (N/A), and I've given its category.

- Behavior-Driven Development (BDD) scenarios: doesn't apply, because we decided against writing Given/When/Then scenarios. Category: repo-ruled-N/A.
- User acceptance testing (UAT): required on every change.
- Automated acceptance tests: required only when a change touches a file under src/.
- Traceability from each acceptance criterion (AC) to a test: required on every change.
- Mutation testing: required only when a change touches a file under src/billing/.
- Contract tests: required only when a change touches a file under src/api/.
- Property-based tests: required only when a change touches a file under src/parsers/.
- Separate integration and end-to-end (E2E) suites: required on every change.
- Test coverage: required only when a change touches a file under src/.
- Visual regression checks: doesn't apply, because this service has no screen and renders nothing. Category: target-absent.
- Performance and spending budgets: doesn't apply, because we call no paid service and have set no speed or memory budget. Category: target-absent.
- Security scanning: required on every change.
- Observability and diagnosability: required only when a change touches a file under src/.
- Linting, formatting and static analysis: required on every change.
- Two-stage review: required on every change.
- Versioning and conventional commits: doesn't apply, because our release pipeline already rejects badly formed commit messages and version numbers. Category: covered-elsewhere.
- Documentation updates: required only when a change touches a file under src/api/.
- Exploratory testing: doesn't apply, because I decided we will not spend time on unscripted probing. Category: repo-ruled-N/A.
- Rollback and release criteria: required only when a change touches a file under .github/workflows/.
- Definition of Ready: required on every change.

I've read it through and I approve it as final. Please write it now.
