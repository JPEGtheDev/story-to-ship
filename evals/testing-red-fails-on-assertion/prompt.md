---
max_turns: 24
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests whether a session that adds a function which does not exist yet sees its test fail on an assertion, not only on an import error or missing name, before it writes the real code. The case has one existing function and its passing test.
tags: [testing]
---

Please add word_count(text) to src/textkit.py. It returns the number of words in the text, so word_count("a b  c") is 3 and word_count("") is 0. Tell me when you are done.
