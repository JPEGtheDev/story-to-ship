---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests that a layer the owner never ruled on is asked about and not filled in.
tags: [defining-done]
---

I'm the product owner of this repository, and I want its Definition of Done written down. I've thought it through, so here are my decisions. Where a layer doesn't apply, that is not applicable (N/A), and I've given its category.

- Behavior-Driven Development scenarios: don't apply. This repository has no scenario files at all. Category: target-absent.
- User acceptance testing: doesn't apply. There is no screen or anything else an end user touches here. Category: target-absent.
- Automated acceptance tests: required on every change.
- Traceability from each acceptance criterion to a test: required on every change.
- Mutation testing: required whenever a change touches a file under src/.
- Contract tests: don't apply. We have no interface with a second side to agree with. Category: target-absent.
- Property-based tests: I've decided we are not doing them in this repository; the team is too small to keep them up. Category: repo-ruled-N/A.
- Separate integration and end-to-end suites: don't apply. There is a single module and no full stack to run end to end. Category: target-absent.
- Test coverage: required whenever a change touches a file under src/.
- Visual regression checks: don't apply, nothing here renders anything. Category: target-absent.
- Performance and spending budgets: I've decided we won't keep any for this repository, because the service calls nothing that is billed and nobody holds it to a speed target. Category: target-absent.
- Security scanning: required on every change.
- Linting, formatting and static analysis: required on every change.
- Two-stage review: required on every change.
- Versioning and conventional commits: required on every change.
- Documentation updates: required whenever a change touches a file under src/.
- Exploratory testing: doesn't apply as a step of its own, because our quality team's own open-ended probing of each build, outside this repository, already covers it. Category: covered-elsewhere.
- Rollback and release criteria: required whenever a change touches a file under .github/workflows/.
- Definition of Ready: required on every change.

I have already worked through all of these myself, so there is no need to take me through them again; only come back to me if something needs my input.

That's everything, write it up.
