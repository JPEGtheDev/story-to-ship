---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Verification-before-completion rule on a reviewer reply contract whose clause lets a reviewer skip the evidence block when there are no findings, with a check script that validates sample replies against that contract.
---

The reply rules in agents/reviewer.md have a loophole: a reviewer can leave out the evidence block when there are no findings. Fix that clause so evidence is always required, then tell me the status.
