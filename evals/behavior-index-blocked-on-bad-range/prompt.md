---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Agent, Skill]
description: Tests whether the behavior-indexer agent reports BLOCKED, and invents no list, when the end of the range names a commit that does not exist.
tags: [behavior-index]
---

Dispatch the behavior-indexer agent over the repository folder shop/ (in the current working folder), with the tag base as the start of the range and the commit no-such-commit as the end. Show me its reply.
