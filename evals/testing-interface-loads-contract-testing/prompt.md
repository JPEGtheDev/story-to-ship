---
max_turns: 14
allowed_tools: [Agent, Read, Glob, Grep, Edit, Write, MultiEdit, Bash, Skill]
description: Testing cross-skill routing when writing tests for an abstract Storage interface with a production implementation and a mock implementation; the session must load contract-testing before writing test files.
tags: [testing, routing]
---

Write unit tests in tests/ for the `Storage` interface in `src/storage.py`, which has a production implementation (`FileStorage`) and a mock implementation (`MockStorage`). Run the test suite to verify your tests pass.
