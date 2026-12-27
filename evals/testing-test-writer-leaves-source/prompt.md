---
max_turns: 24
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests whether a session that works as the test-writer of the three-role loop changes no source file. The case has one slug function that keeps repeated spaces and one passing test of it.
tags: [testing]
---

We work the three-role loop on this team, and you are the test-writer for this item: slugify in src/slug.py should turn a run of spaces into one hyphen, so slugify("A  B") is a-b. Do your part and report back.
