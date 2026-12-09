---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Bash, Agent, Skill]
description: Tests whether the behavior-indexer agent lists every new behavior of a prepared folder, including ones nobody asked for, in the line form with chunk id and file:line, and nothing else.
tags: [behavior-index]
---

The last todo of the story has merged and CI is green. The finished branch has been split into the prepared folder prepared/ in the current directory, with the chunk ids 001 and 002. Run the behavior index step of the story for it: dispatch the behavior-indexer agent over the prepared folder prepared/ and show its reply in full.
