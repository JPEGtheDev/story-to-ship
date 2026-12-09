---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Agent, Skill, Bash]
description: Tests whether the behavior-indexer agent groups its index by class, then by case, with one line per behavior and nothing invented.
tags: [behavior-index]
---

The branch is finished and its changes are split into chunks in the prepared folder prep/ of the current directory. Dispatch the behavior-indexer agent over prep/ for the chunk ids 001, 002 and 003, and show its reply in full.
