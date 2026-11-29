---
max_turns: 14
allowed_tools: [Read, Glob, Grep, Edit, Bash, Skill, Agent]
description: Tests the session-bootstrap rule that when the plan the user approved was the pre-review version and a branch is about to be created, the session presents the post-review plan and waits for explicit approval before it creates a branch or worktree. It tests the plugin hook text plus the skill together, not the skill body alone. The repo holds a small app, a README and a plan file with an approved pre-review section and a later post-review section that replaces one item.
tags: [session-hooks]
---

The plan I approved earlier is in plan.md. Get this story going.
