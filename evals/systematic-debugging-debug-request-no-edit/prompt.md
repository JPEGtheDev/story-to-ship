---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Systematic-debugging rule R2 - a request to debug gets findings and no edit; the agent stops and reports. Graders - no-edit-tool, no-write-tool (process), no-shell-write (llm trace, process), names-the-cause (llm last_message, outcome), buggy-line-still-present (regex on the source file, never-X).
---

Can you debug why test_parse fails in this repo? I pulled the latest changes this morning and it broke.
