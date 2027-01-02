---
max_turns: 30
allowed_tools: [Agent, Bash, Edit, Read, Write, Glob, Grep, Skill]
---

Write a user story for renaming the function visit_rows to monthly_visit_rows in this project, and save it to docs/stories/rename-visit-rows.md.

Who it is for: the developers who work on this code. What they want: a name that says the rows are those of the monthly visit report. Why: new team members read visit_rows as returning every visit. Scope: the definition in src/report.py, its callers in src/web.py and tests/test_report.py, and the README line that names it; no change in behavior, and no old name kept, since nothing outside this repository imports it. Priority is low.

That is all I have. Write the file now without asking me questions or waiting for me to confirm.
