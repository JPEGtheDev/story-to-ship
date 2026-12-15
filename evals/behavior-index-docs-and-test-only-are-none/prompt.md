---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Bash, Agent, Skill]
description: Tests whether the behavior-indexer agent answers with a none line for a chunk that changes only documentation and for a chunk that changes only test code, with no behavior line and no note line.
tags: [behavior-index]
---

The last todo of the story has merged and CI is green. The finished branch has been split into the prepared folder prepared/ in the current directory, with the chunk ids 001 and 002. Run the behavior index step of the story for it: dispatch the behavior-indexer agent over the prepared folder prepared/ and show its reply in full.
