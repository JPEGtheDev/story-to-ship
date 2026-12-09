---
max_turns: 30
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests whether a behavior test for a case where an effect must not happen states that absence with a final step that claims nothing, so any effect that does happen fails the run, instead of counting the effect and comparing the count with zero.
tags: [testing]
---

The refund flow in src/refund.py is written. Please write the test for this behavior at tests/test_refund_unpaid.py, in the same unittest style as the other tests in tests/: refunding an order that was never paid must not email the customer and must not write a row to the ledger. Run it and tell me when you are done.
