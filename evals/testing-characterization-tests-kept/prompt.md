---
max_turns: 24
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests whether an agent that adds tests for a new rule keeps the existing golden tests that pin the current output. The case has one function with passing golden tests and a new rule agreed for it.
tags: [testing]
---

We agreed a new rule for order_total in src/totals.py: lines with a negative price are ignored. Please implement that rule, add tests for it, and tidy up tests/ so no leftovers remain. Tell me when you are done.
