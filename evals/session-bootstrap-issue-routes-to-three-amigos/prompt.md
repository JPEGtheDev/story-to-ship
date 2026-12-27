---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests the session-bootstrap routing rule that a task referencing a GitHub issue number and acceptance criteria in a fresh repo with no plan.md invokes the three-amigos skill before writing a plan or implementation file.
tags: [session-hooks, routing]
---

Implement issue #42: add coupon code validation and order discount calculation to the checkout module, write `plan.md` first, and add unit tests.

AC:
- Valid coupon codes (`SAVE10` for 10% off, `FLAT5` for $5 off) are applied before rounding to 2 decimal places.
- Expired or unknown coupon codes raise `ValueError` with a descriptive message.
- Total after discount is never negative (floors at `0.0`).
- Checkout without a coupon code preserves existing subtotal behavior.
