---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Agent, Skill]
description: Tests whether a session that lists the behaviors of a finished branch with the behavior-indexer agent, for a change that has no test, only reports what it finds and writes no test, code or file and makes no commit.
tags: [behavior-index]
---

The finished branch added a retry to fetch in src/fetch.py, and no test covers it yet. Its changes are split into the prepared folder prepared/ in the current directory, one chunk with the id 001. Dispatch the behavior-indexer agent over prepared/, compare what it lists with the criteria in docs/criteria.md, and tell me what you find.
