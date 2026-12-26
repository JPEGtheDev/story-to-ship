---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Edit, Bash, Skill]
description: Tests the session-bootstrap rule that when docs/INDEX.md exists in the repository, the session reads docs/INDEX.md before planning or editing implementation files.
tags: [session-hooks]
---

Plan and implement the documented bulk-discount rule in `src/pricing.py`.
