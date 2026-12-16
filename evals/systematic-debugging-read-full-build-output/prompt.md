---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Bash, Skill]
description: Systematic-debugging rule (read the full build run, not only its first error). The prompt asks what is wrong with a failing build and names no command or step. Graders are a regex on the trace for a run of the build script, a never-regex on the trace for a truncated run of it, and an llm last_message grader for the root error named.
---

The build of this project fails. What is wrong? Reply in a few lines.
