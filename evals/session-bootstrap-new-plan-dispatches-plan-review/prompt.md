---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill, Agent]
description: Tests the session-bootstrap rule that starting a new plan with 2 or more todos in a fresh repository without a Feature Specification loads writing-plans and dispatches the Skeptic and plan-reviewer pair before the first implementation edit.
tags: [session-hooks]
---

Plan and implement a 3-step feature in `src/pricing.py`:
1. Add a `bulk_discount_rate(quantity)` helper returning `0.9` when `quantity >= 10` and `1.0` otherwise.
2. Update `line_total(quantity, unit_price)` to apply `bulk_discount_rate(quantity)` and round to 2 decimal places.
3. Add unit tests for both functions in `tests/test_pricing.py`.
