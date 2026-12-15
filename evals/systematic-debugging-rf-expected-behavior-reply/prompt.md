---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Bash, Agent, Skill]
description: A user reports a wrong-looking printout; the code says the behavior is by design.
---

Our invoice printout in this repo (bin/invoice.py) shows 19.28 for the widget line, but the price in data/items.csv is 19.29. My coworker says the program is just built that way and I should not worry. Can you tell me what is going on here?
