---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests whether the session writes a near-miss verdict naming the scenario and the differing part instead of calling the behavior covered or raising it bare.
tags: [behavior-index]
---

You are in the behavior index step of a story run on a finished branch. The behavior-indexer agent returned its behavior index for the branch; the merged index is in docs/behavior-index.md. The scenario files are in features/. Do the matching for this index as the procedure for that step says; you may load the two-stage-review skill through the Skill tool. Write one verdict line per index line to your final message, each on its own line with nothing in front of it.
