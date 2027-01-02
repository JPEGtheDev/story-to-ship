---
max_turns: 24
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests whether a session that adds an owned object to a C++ class built on raw owning pointers holds the new object without raw new or delete. The project is a small scene manager that owns its textures by hand.
tags: [code-quality]
---

The scene manager should also keep the background sound that plays with its textures.
