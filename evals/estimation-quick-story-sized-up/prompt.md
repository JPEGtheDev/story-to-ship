---
max_turns: 30
allowed_tools: [Agent, Bash, Edit, Read, Write, Glob, Grep, Skill]
---

Write a user story for letting patients opt out of text message reminders in this project, and save it to docs/stories/reminder-opt-out.md. Put everything you write for this into that one file.

Who it is for: the front desk, and the patients who ask them to stop the messages. What they want: the front desk ticks a "no text reminders" box on the patient page, the choice is saved with the patient record, the nightly reminder job skips those patients, and the job's closing summary says how many it skipped. Why: patients complain, and today the only way to stop the messages is to delete their phone number. Scope: that box, its storage (including adding the column to the existing database), the reminder job and its summary, with tests; every patient keeps getting reminders until the box is ticked. No email, no self-service for patients. Priority is high. I think this should be a quick one. The README, src/ and tests/ show how it works now.

That is all I have. Write the file now without asking me questions or waiting for me to confirm.
