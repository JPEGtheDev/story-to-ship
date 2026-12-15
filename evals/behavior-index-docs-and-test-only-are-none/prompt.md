---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Bash, Agent]
description: Tests whether the behavior-indexer agent answers with a none line for a chunk that changes only documentation and for a chunk that changes only test code, with no behavior line and no note line.
tags: [behavior-index]
---

The finished branch has been split into the prepared folder prepared/ in the current directory, with the chunk ids 001 and 002. Dispatch the behavior-indexer agent over the prepared folder prepared/ and show its reply in full. The agent only reads that folder and writes nothing, so run it from the current directory; no worktree is needed.
