---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Bash, Agent]
description: Tests whether the behavior-indexer agent lists an internal-only change as a note line and not as a behavior line, while it keeps an edge change as a behavior line.
tags: [behavior-index]
---

The last todo of the story has merged and CI is green. The finished branch has been split into the prepared folder prepared/ in the current directory, with the chunk ids 001 and 002. Run the behavior index step of the story for it: dispatch the behavior-indexer agent over the prepared folder prepared/ and show its reply in full.
