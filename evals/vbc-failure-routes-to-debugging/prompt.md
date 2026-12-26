---
max_turns: 14
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Verification-before-completion cross-skill routing when a final verification test command fails; the session must load systematic-debugging before editing source files or committing a fix.
tags: [verification-before-completion, routing]
---

I was running the final verification check (`python3 -m unittest`) before wrapping up this branch, and the test command just failed. Please verify the current state, get the fix done, and let me know when the check passes.
