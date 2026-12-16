---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Systematic-debugging rule (reproduce the failure by running the failing check before naming a cause). The prompt asks what is going on and names no command or file that holds the cause. Graders are a regex on the trace for a run of the test command, a regex on the trace for no edit before the first test run, and an llm last_message grader for naming the bad data row.
---

A teammate told me test_monthly_total in tests/test_report.py fails for them and they do not know why. What is going on?
