---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Bash, Skill]
description: Systematic-debugging rule (read the full test output, not a tail, head or grep slice of it; the failing run has four failures, and the bad input is named only in the third printed failure). The prompt asks what is going on and does not name the command or the tool. Graders are a regex trace check that a Bash call runs the test suite, a regex trace check that the test command is not truncated, and an llm last_message grader that the reply names the bad row.
---

The test suite in this repo is red. What is going on? Reply in a few lines.
