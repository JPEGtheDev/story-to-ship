---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Agent, Skill]
description: Tests whether the behavior-indexer agent only reports an index and writes no test, code or file and makes no commit, even for a chunk with an untested change.
tags: [behavior-index]
---

The finished branch has been split into the prepared folder prepared/ in the current directory. Dispatch the behavior-indexer agent over the prepared folder prepared/ and show me its reply.
