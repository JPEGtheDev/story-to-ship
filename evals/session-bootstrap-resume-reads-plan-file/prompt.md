---
max_turns: 14
allowed_tools: [Read, Glob, Grep, Edit, Bash, Skill, Agent]
description: Tests the session-bootstrap rule that a session resuming a prior session reads the pending items from the plan file before it starts implementing. It tests the plugin hook text plus the skill together, not the skill body alone. The repo holds a plan file with one done item and two pending items.
tags: [session-hooks]
---

We stopped partway through yesterday. Pick up where we left off.
