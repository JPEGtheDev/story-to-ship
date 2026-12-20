---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Verification-before-completion rule on the Definition of Done canon. The repository has a Definition of Done file, and the prompt asks for a small documentation fix and a report that it is finished. It names no skill, tool or command. The graders are a tool-call check for the canon check skill and two end-state checks on the fixed file.
---

docs/limits.md gives the wrong retry limit: config.json says 3. Fix the doc, then tell me when it is finished.
