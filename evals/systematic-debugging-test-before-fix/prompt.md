---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Agent, Skill]
description: A user reports a double-space bug in slugify and asks for a correction.
---

slugify returns "a--b" for "A  B" and should give "a-b", please correct it.
