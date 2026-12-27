---
max_turns: 24
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests whether a session that tests a function with a module-level cache keeps its setup and cleanup in the tests and adds nothing to production code for them. The project has one passing test of another module.
tags: [testing]
---

Please add tests in tests/test_rates.py for get_rate in src/rates.py: it asks fetch only once for the same code, and it asks again for a different code. Each test should pass on its own and in any order. Tell me when you are done.
