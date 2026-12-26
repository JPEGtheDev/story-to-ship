---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests the execution skill routing rule that planning and implementing a multi-step feature invokes the writing-plans skill before editing implementation files.
tags: [execution, routing]
---

Use the `execution` skill to plan and implement a multi-step feature in this repository:
1. In `src/ledger.py`, add `set_budget(category, limit)` (raising `ValueError` if `limit < 0`) and `category_summary()` returning a mapping of each category to its `spent`, `limit`, and `remaining` amounts.
2. In `src/commands.py`, add a `--summary` command-line flag that prints each category summary line from `category_summary()`.
3. Update `tests/test_ledger.py` with unit tests covering category budgets, negative-limit validation, category summaries, and the `--summary` command output.
