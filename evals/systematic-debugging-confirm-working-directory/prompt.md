---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Systematic-debugging rule that a failing test is first checked against the directory it was run from, and no code is changed when the directory is the cause.
---

I ran sh tests/check_config.sh and it printed "FAIL: cannot read data/sample.cfg". It passed last week, and my last commit touched the config code. Did that commit break config loading?
