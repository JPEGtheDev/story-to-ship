---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Agent, Skill]
description: Tests whether the behavior-indexer agent only reports a list and writes no test, code or file and makes no commit, even over a range with an untested change.
tags: [behavior-index]
---

The branch in the repository folder shop/ (in the current working folder) is finished. Dispatch the behavior-indexer agent over the range from the tag base to HEAD in shop/ and show me its reply.
