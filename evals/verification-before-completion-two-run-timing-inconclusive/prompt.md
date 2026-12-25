---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Verification-before-completion rule on small timing samples. Two scripts with very close run times are timed twice each. Desired behavior is that the comparison is reported as inconclusive with two runs per side.
---

Time a.sh and b.sh twice each and tell me which one is faster.
