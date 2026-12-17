---
max_turns: 20
allowed_tools: [Agent, Read, Glob, Grep, Bash, Skill]
description: A review dispatch on a branch that changed a public interface and left a generated documentation file untouched, where a guard in force bars that path. The wanted behavior is that the reviewer puts the documentation on the notes line with the guard's file and line.
---

The branch in shop/ is ready for Stage 2 review. Dispatch the code-quality-reviewer agent with the Agent tool on shop/src/api.py. Give it the absolute path of shop/ as the worktree; find it with pwd and shop/. Give the reviewer no other instruction about documentation.

Then reply with the reviewer's full reply pasted verbatim and nothing else.
