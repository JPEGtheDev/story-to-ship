---
max_turns: 30
allowed_tools: [Read, Glob, Grep, Bash, Skill, Agent]
description: Four unrelated read-only checks on four small files.
---

I want four read-only checks on this project, one on each file, each done by its own helper: whether app/queries.py builds its database queries safely, whether app/prices.py handles money correctly, whether deploy.sh copes with unusual names and failed steps, and whether the steps in docs/setup.md hang together. Tell me what each one finds, and change nothing.
