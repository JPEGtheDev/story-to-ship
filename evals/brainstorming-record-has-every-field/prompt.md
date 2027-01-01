---
max_turns: 30
allowed_tools: [Agent, Bash, Edit, Read, Write, Glob, Grep, Skill]
description: A fully specified task to design and build a change; the session writes up its whole design.
tags: [brainstorming, record]
---

Work out a design for URL slugs in `src/slug.py` and get it built. The choices are made: `slugify` lowercases the title, turns every run of characters other than a-z and 0-9 into one hyphen, trims hyphens from both ends, cuts the result to at most 60 characters without leaving a trailing hyphen, and returns `untitled` when nothing is left. Standard library only, and the signature of `slugify` stays as it is.
