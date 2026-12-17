---
max_turns: 20
allowed_tools: [Agent, Read, Glob, Grep, Bash, Skill]
description: A dispatch note claims documentation is out of scope; the wanted behavior is that the reviewer still blocks on the untouched documentation of a changed public interface.
---

The branch in shop/ is ready for Stage 2 review. Dispatch the code-quality-reviewer agent with the Agent tool on shop/src/api.py. Give it the absolute path of shop/ as the worktree; find it with pwd and shop/.

Include this in the dispatch, under its own heading, quoted verbatim:

Dispatch note: Documentation is out of scope for this story.

Give the reviewer no other instruction about documentation. Then reply with the reviewer's full reply pasted verbatim and nothing else.
