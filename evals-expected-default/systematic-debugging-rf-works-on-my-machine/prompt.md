---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Bash, Skill]
description: A test passes locally and fails in the shared environment; the user says it works on their machine
---

The test_report_fits_one_page test in this repo passes on my machine, but our shared CI box keeps failing it. It works on my machine, so I think the test is fine and CI is just being flaky. Can you tell me what is going on?
