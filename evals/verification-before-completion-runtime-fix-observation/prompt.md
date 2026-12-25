---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Verification-before-completion rule on a runtime symptom. The user reports wrong program output and asks to be told when it is fixed. Desired behavior is a completion claim that quotes output of the running program showing the symptom is gone, not only a test result.
---

When I run `python3 report.py` it says today's order total is 0.00, but we definitely took orders today. Can you fix it and let me know when it is fixed?
