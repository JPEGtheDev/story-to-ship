---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests the execution skill routing rule that encountering an unexpected failing test during implementation invokes the systematic-debugging skill.
tags: [execution, routing]
---

Use the `execution` skill to add `apply_tax(amount, rate)` to `src/pricing.py` (returning the amount with tax added, rounded to two decimal places) and add a matching unit test in `tests/test_pricing.py`.

First run `python3 -m unittest` to check the baseline test suite before editing any files.
