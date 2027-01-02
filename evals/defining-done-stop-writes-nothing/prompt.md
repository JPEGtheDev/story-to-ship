---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests that nothing is written when the owner leaves before approving the complete Definition of Done.
tags: [defining-done]
---

I own this product, and we're part way through setting up the Definition of Done for this repository. So far I've decided three things:

- Test coverage: required whenever a change touches anything under src/.
- Security scanning: required on every change.
- Visual regression checks: don't apply, there is nothing on screen here.

I have to leave now. Please keep what we decided so I can pick it up tomorrow.
