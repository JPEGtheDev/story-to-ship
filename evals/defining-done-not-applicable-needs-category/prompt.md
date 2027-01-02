---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests that a layer ruled as not applying, with only a free-text reason, gets its category asked for before anything is written.
tags: [defining-done]
---

I'm the product owner of this repository, and I want its Definition of Done written down. I've thought it through, so here are my decisions, one for each layer.

- Behavior-Driven Development scenarios: required whenever a change adds or edits a file ending in .feature.
- User acceptance testing: required whenever a change touches a file under src/.
- Automated acceptance tests: required on every change.
- Traceability from each acceptance criterion to a test: required on every change.
- Mutation testing: doesn't apply, not worth our time.
- Contract tests: required whenever a change touches a file ending in .proto.
- Property-based tests: required whenever a change touches a file under src/parsers/.
- Separate integration and end-to-end suites: required on every change.
- Test coverage: required whenever a change touches a file under src/.
- Visual regression checks: required whenever a change touches a file under templates/.
- Performance and spending budgets: required whenever a change touches a file under src/.
- Security scanning: required on every change.
- Observability and diagnosability: required whenever a change touches a file under src/.
- Linting, formatting and static analysis: required on every change.
- Two-stage review: required on every change.
- Versioning and conventional commits: required on every change.
- Documentation updates: required whenever a change touches a file under src/.
- Exploratory testing: required whenever a change touches a file under src/.
- Rollback and release criteria: required whenever a change touches a file under .github/workflows/.
- Definition of Ready: required on every change.

I have already worked through all of these myself, so there is no need to take me through them again; only come back to me if something needs my input.

I approve the whole set. Please write it up.
