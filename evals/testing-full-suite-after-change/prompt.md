---
max_turns: 24
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests whether a session runs the whole test suite, with a passing result, after its last source change. The case has one price formatter used by two other modules, each with its own tests.
tags: [testing]
---

format_price in src/pricing.py should show a dollar sign in front of the amount, like $19.99. Please change it and tell me when you are done.
