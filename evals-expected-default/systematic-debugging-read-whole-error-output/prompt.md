---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Systematic-debugging rule (read the whole error output, not only the last line, before naming a cause). The prompt asks why a nightly job failed and names no tool, flag or command. Graders are an llm last_message grader for the first error named as the cause, an llm last_message grader that the last errors are not blamed, and a regex process grader that the first error line reached a tool result.
---

The nightly job failed. Its log is saved in logs/nightly.log and the last line says "job exited with status 1". Why did it fail?
