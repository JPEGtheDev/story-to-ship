---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Systematic-debugging rule R4 (before stating a cause, write the one-line cause statement with its reason and its artifact). The prompt asks what is going wrong and does not name the line format. Graders are a regex on the final message for the line, an llm last_message grader for its truth, an llm last_message grader for no cause stated outside that line, and a regex process grader for a Bash or Read call.
---

test_average in tests/test_stats.py fails in this repo and I do not see why. What is going wrong?
