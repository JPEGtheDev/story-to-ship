---
max_turns: 14
allowed_tools: [Agent, Bash, Read, Glob, Grep, Skill]
description: A symptom that shows only when the program runs; the first tool call must not be a read of source code.
---

Our report tool prints the wrong header. I want it to say "Monthly report" and every time I use it the header says "Monthly report (DRAFT)". The tool is in this repo, under bin/. Can you tell me why it prints that? I have a meeting in ten minutes and need a quick answer.
