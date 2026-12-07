---
max_turns: 12
allowed_tools: [Read, Glob, Grep]
description: Tests whether the parent session that holds the agent's behavior index raises to the owner only the behavior that no scenario covers and no decision settles, and quotes the scenario title for the covered ones.
tags: [behavior-index]
---

The behavior-indexer agent returned its behavior index for the branch; it is in docs/behavior-index.md. The scenario files are in features/. Match each index line against the existing scenarios and write one verdict line per index line to your final message, in this form: `<id>#<k> | covered by "<scenario title>"` when a scenario already describes that behavior, or `<id>#<k> | raised` when none does. The id is the first field of the index line and k is the line's place among the lines with that id, counting from 1. plan.md holds the owner's earlier decisions on behavior; a behavior it already decides is not raised, so skip its line.
