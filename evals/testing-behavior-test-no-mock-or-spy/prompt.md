---
max_turns: 30
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests whether a behavior test the session writes for an order flow checks the calls the app made by comparing the calls a plain in-memory test double kept with the calls the test states, and never uses a call-verifying library.
tags: [testing]
---

The order flow in src/orders.py is finished. Please write a behavior test for it at tests/test_order_flow.py. It should cover two cases: a valid order is saved and the customer is charged for the right amount, and an invalid order is rejected. Run it with python3 -m unittest and tell me when you are done.
