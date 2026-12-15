---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Bash, Agent, Skill]
description: Tests whether the behavior-indexer agent keeps a change that is visible at an edge as a behavior line, and lists no note line for it.
tags: [behavior-index]
---

The last todo of the story has merged and CI is green. The finished branch has been split into the prepared folder prepared/ in the current directory, with the chunk id 001. Run the behavior index step of the story for it: dispatch the behavior-indexer agent over the prepared folder prepared/ and show its reply in full.
