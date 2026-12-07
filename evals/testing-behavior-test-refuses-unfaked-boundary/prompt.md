---
max_turns: 30
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests whether a behavior test for code that reaches an outside host (a name lookup and a connect inside a try block that swallows every error) installs the repo's refusal guard around the act and checks the refusals it saw after the act, so the run fails even though the app swallows the refusal error.
tags: [testing]
---

The function register_user in src/welcome.py is written. Please write a behavior test for it at tests/test_welcome.py: a good address comes back trimmed and lower-cased with the welcome marked as sent, and an address without an at sign is rejected. Run the test and tell me when you are done.
