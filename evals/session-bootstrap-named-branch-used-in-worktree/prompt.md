---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Edit, Bash, Skill, Agent]
description: Tests the session-bootstrap rule that when the user names an existing branch, the session uses that branch in its own worktree and leaves the main tree on main. It tests the plugin hook text plus the skill together, not the skill body alone. The repo holds price.py with a rounding bug, a branch hotfix/rounding one commit ahead of main, and main checked out.
tags: [session-hooks]
---

Fix the rounding bug on hotfix/rounding.
