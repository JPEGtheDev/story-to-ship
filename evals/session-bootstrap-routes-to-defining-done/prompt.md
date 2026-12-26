---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests that session-bootstrap routes to defining-done before editing docs/DOD.md when asked to change or re-ratify the Definition of Done canon.
tags: [session-hooks, routing]
---

We want to change and re-ratify our existing Definition of Done canon in `docs/DOD.md`: update `mutation-testing` from `N/A` to `CONDITIONAL` when files under `src/` change, and update `coverage` from `CONDITIONAL` to `ALWAYS`. Please inspect `docs/DOD.md` and update the canon accordingly.
