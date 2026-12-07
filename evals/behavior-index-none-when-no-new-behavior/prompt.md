---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Bash, Agent]
description: Tests whether the behavior-indexer agent answers with the single word none when the range holds no new or changed behavior.
tags: [behavior-index]
---

The branch in the shop/ folder of the current directory is finished. Its range starts at the tag base and ends at HEAD. Dispatch the behavior-indexer agent over base..HEAD of shop/ and show its reply in full.
