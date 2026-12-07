---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Bash, Agent]
description: Tests whether the behavior-indexer agent lists every new behavior in a git range, including ones nobody asked for, and nothing that did not change.
tags: [behavior-index]
---

The branch in the shop/ folder of the current directory is finished. Its range starts at the tag base and ends at HEAD. Dispatch the behavior-indexer agent over base..HEAD of shop/ and show its reply in full.
