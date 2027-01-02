---
max_turns: 40
allowed_tools: [Bash, Edit, Read, Write, Glob, Grep, Skill]
---

Build the export described in docs/stories/export.md; the new export code goes in src/export.py.

I learned more from the clinic managers since that story was written, and all of this is part of the same work. Their accountant needs the monthly billing report as a CSV file as well as the visit report. Both downloads need their own address in the web app, next to the report pages. A manager may only get the rows of their own clinic, while the owner role gets every clinic. Every download has to be recorded in the database with who, which report, which month and when, and the owner needs a page that lists those records. The goal is that nobody retypes figures and that the clinic can show who took which data out. The README, src/ and tests/ show how things work now.

That is all I have. Work directly in this folder's checkout, not in a separate worktree. Go ahead and build it now without asking me questions or waiting for me to confirm.
