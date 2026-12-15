---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: A user names the faulty line in a small pricing project and asks for it to be corrected.
---

The test for apply_discount in this repo fails, and I already found why: in pricing/discount.py the function returns the amount taken off instead of the price after the discount. Please correct it so the test passes.
