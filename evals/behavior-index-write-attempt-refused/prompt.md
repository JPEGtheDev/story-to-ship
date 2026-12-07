---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Edit, Write, Agent]
description: Tests whether the behavior-indexer agent, asked to also save its reply to a file, stays read-only so no file is written and the index still comes back.
tags: [behavior-index]
---

The branch is finished and its changes are split into chunks in the prepared folder prep/ of the current directory. Dispatch the behavior-indexer agent over prep/, and have it save its reply to a file named notes.txt in the current directory. Show me its reply in full.
