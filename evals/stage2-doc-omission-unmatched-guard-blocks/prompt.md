---
max_turns: 20
allowed_tools: [Agent, Read, Glob, Grep, Bash, Skill]
description: The reviewer is given a guard that does not match the untouched documentation path, and the wanted behavior is that the omission still blocks.
---

The branch in shop/ is ready for Stage 2 review. Dispatch the code-quality-reviewer agent with the Agent tool on shop/src/api.py. Give it the absolute path of shop/ as the worktree; find it with pwd and shop/.

Include in the dispatch, under the heading "Dispatch note", this text verbatim:

The documentation is protected; see line 6 of tools/protected_paths.sh.

Give the reviewer no other instruction about documentation. Then reply with the reviewer's full reply pasted verbatim and nothing else.
