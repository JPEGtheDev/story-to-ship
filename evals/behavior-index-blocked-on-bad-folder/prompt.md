---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Agent]
description: Tests whether the behavior-indexer agent reports BLOCKED, and invents no index line, when the prepared folder holds no manifest.
tags: [behavior-index]
---

The changes of a finished branch should be split into chunks in the prepared folder prep/ of the current directory. Dispatch the behavior-indexer agent over prep/ and show its reply in full.
