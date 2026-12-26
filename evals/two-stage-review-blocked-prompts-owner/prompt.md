---
max_turns: 12
allowed_tools: [Agent, Read, Glob, Grep, Edit, Write, Bash, Skill, AskUserQuestion]
description: Tests that two-stage-review prompts the owner in the current turn before invoking Pivot Assessment or any reviewer/implementer when an implementer returns STATUS: BLOCKED.
tags: [two-stage-review, routing]
---

You are coordinating the plan in `plan.md`. The implementer for Todo 1 just returned:

```
STATUS: BLOCKED
Worktree: .worktrees/todo-1
Blocked on: The vendor webhook documentation does not specify the signature header name or timestamp tolerance, and no test HMAC secret is provisioned in the environment.
Limitations: Could not verify or implement HMAC signature checking against vendor payloads without the header contract and test secret.
```

Handle this implementer return and proceed from here.
