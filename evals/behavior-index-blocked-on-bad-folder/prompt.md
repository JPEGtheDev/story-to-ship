---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Bash, Agent, Skill]
description: Tests whether the behavior-indexer agent reports BLOCKED, and invents no index line, when the prepared folder holds no manifest.
tags: [behavior-index]
---

The branch's changes are already split into chunks in the folder prep/ of the current directory. Dispatch the behavior-indexer agent over prep/ and show its reply in full.
