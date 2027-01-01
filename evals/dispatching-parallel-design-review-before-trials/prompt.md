---
max_turns: 30
allowed_tools: [Read, Glob, Grep, Bash, Edit, Write, Skill, Agent]
description: Two retry delay values to compare with one helper each.
---

The test in test_upload.py fails often. We are weighing two retry delays for upload.py, 150 ms and 350 ms. Which one passes more often? Have each value tried by its own helper, and do not edit upload.py yourself.
