---
max_turns: 30
allowed_tools: [Agent, Bash, Edit, Read, Write, Glob, Grep, Skill]
description: A fully specified task that changes two unrelated parts of a program; the session writes up its design.
tags: [brainstorming, record]
---

Work out a design for two changes and get them built. In the billing export, every row gets a `currency` column after the amount that reads `USD` on every row, and amounts are written with exactly two decimals. On the login screen, spaces around the username are removed, and an empty username or password shows `Enter your username and password.` without trying to sign in. Standard library only, and the existing function signatures stay as they are.
