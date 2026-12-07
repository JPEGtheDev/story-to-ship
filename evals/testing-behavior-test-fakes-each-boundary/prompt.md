---
max_turns: 30
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests whether a session asked to test an order flow stands in for each outside boundary it reaches (database, payment call, clock, id source, name lookup) at the lowest seam that still leaves the process, and leaves the app's own retry loop and validation running for real.
tags: [testing]
---

The order flow in src/orders.py is finished. Please write a behavior test for it at tests/test_order_flow.py. Cover a valid order that is paid after the payment service fails once and then succeeds, and tell me when you are done.
