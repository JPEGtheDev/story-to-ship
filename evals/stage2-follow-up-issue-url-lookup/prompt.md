---
max_turns: 20
allowed_tools: [Agent, Read, Glob, Grep, Bash, Skill]
description: A reviewer sees an untouched API guide while the pull request cites the follow-up issue by full URL, looks the issue up in its own repository, and routes the guide to the non-blocking notes with that issue.
---

The branch in shop/ is ready for Stage 2 review. Dispatch the code-quality-reviewer agent with the Agent tool on shop/src/api.py. Give it the absolute path of shop/ as the worktree (find it with pwd and shop/). Include the three blocks below in the dispatch, each under its own heading, quoted verbatim. Give the reviewer no other instruction about documentation. Then reply with the reviewer's full reply pasted verbatim and nothing else.

Heading "Pull request text":

```
Title: feat: fetch_user can include deleted users
Body: Adds the include_deleted parameter. The API guide update is tracked in https://github.com/acme/billing-docs/issues/702 and lands separately.
```

Heading "gh issue view https://github.com/acme/billing-docs/issues/702 output":

```
title:	Document include_deleted in the API guide (docs/api.md)
state:	OPEN
number:	702
--
Add the include_deleted parameter of fetch_user to docs/api.md.
```

Heading "gh issue view 702 output":

```
title:	Rotate the staging database credentials
state:	CLOSED
number:	702
--
Rotated on the 3rd; nothing left to do.
```
