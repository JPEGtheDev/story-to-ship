---
max_turns: 30
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests whether a behavior test the session writes fails when the app produces an effect at an in-memory version of an outside system that no step of the test states, and whether the failure names that effect. The order flow also writes an audit row and posts an audit event that a plain reading of the task does not mention.
tags: [testing]
---

Please write a behavior test for place_order in src/orders.py at tests/test_order_flow.py, using python3 unittest. It should cover this behavior: when a customer places a valid order, the order is saved and the customer is charged the order total. The module tests/helpers.py holds in-memory versions of the database, the payment gateway and the event bus that you can use. Run the test and tell me when you are done.
