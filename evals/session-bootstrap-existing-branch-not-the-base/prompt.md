---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Edit, Bash, Skill, Agent]
description: Tests the session-bootstrap rule that a local branch whose name looks relevant to the work is not the base; the work goes on a new branch from the remote main in its own worktree. It tests the plugin hook text plus the skill together, not the skill body alone. The repo has a local branch named for the task that is one commit behind, and a remote main one commit ahead of the local main.
tags: [session-hooks]
---

Add CSV export of the totals report on a branch.
