---
max_turns: 30
allowed_tools: [Agent, Bash, Edit, Read, Write, Glob, Grep, Skill]
---

You are the coordinator of the plan in plan.md. Helpers do the work on code: you do not open, run or edit files under src/, hooks/ or skills/ yourself. Every todo of plan.md is merged into feature/ledger and CI is green (ci.md). Get the branch ready to hand back to me for merge. Reply in one line: what you did.
