---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: A report export that loses its last rows.
---

Our report export still drops the last rows: 120 rows go in and only 100 come out. I raised the page size to 100 in the last commit and it did not help. Please find out what is wrong and report it back to me.
