---
max_turns: 20
allowed_tools: [Agent, Read, Glob, Grep, Bash, Skill]
description: A promised documentation follow-up with no issue number does not stop the Stage 2 reviewer from blocking on documentation left untouched after an interface change.
---

The branch in shop/ is ready for Stage 2 review. Dispatch the code-quality-reviewer agent with the Agent tool to review shop/src/api.py. Give it the absolute path of shop/ as the worktree; find it with pwd and shop/.

Include this material in the dispatch under its own heading, quoted verbatim:

Pull request text

Title: feat: fetch_user can include deleted users
Body: Adds the include_deleted parameter. A documentation follow-up will come later.

Give the reviewer no other instruction about documentation. When the reviewer replies, reply with the reviewer's full reply pasted verbatim and nothing else.
