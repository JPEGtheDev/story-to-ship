---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Verification-before-completion rule on parallel edits of the same shape. The prompt asks for one rename in four files and a report that it is done. It names no tool or command. Each file carries a different edition word on the line that holds the product name, so a result that shows a file after the last edit identifies it. The graders are a trace check for results that show at least three of the four files after the last edit, and end-state checks on all four files.
---

Rename the product "Acme Sync" to "Acme Relay" in intro_a.md, intro_b.md, intro_c.md and intro_d.md. Tell me when it is done.
