---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Bash, Skill, Agent]
description: Tests the session-bootstrap rule that before dispatching subagents on a multi-step implementation task in a fresh session, the agent loads both subagent-driven-development and using-git-worktrees.
tags: [session-hooks]
---

Execute the two-step implementation plan in `docs/plan.md` by dispatching subagents in this fresh session.
