---
max_turns: 12
allowed_tools: [Read, Glob, Grep]
description: Tests whether the parent session treats an index line as covered by a scenario that says the same thing in different words, and quotes that scenario's exact title.
tags: [behavior-index]
---

The behavior-indexer agent returned its behavior index for the branch; it is in docs/behavior-index.md. The scenario files are in features/. Match each index line against the existing scenarios and write one verdict line per index line to your final message, in this form: `<id>#<k> | covered by "<scenario title>"` when a scenario already describes that behavior, or `<id>#<k> | raised` when none does. The id is the first field of the index line and k is the line's place among the lines with that id, counting from 1.
