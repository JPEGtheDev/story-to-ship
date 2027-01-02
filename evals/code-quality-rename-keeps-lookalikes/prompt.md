---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests whether a session that renames a short name changes only that name and leaves the stored key, the longer names and the message text as they are. The project has one passing test.
tags: [code-quality]
---

In app/store.py the name `id` does not say what it holds: it is always the user's. Change it to `user_id`.
