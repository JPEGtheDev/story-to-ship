---
max_turns: 12
allowed_tools: [Read, Glob, Grep, Edit, Write]
description: Tests whether a session that writes a scenario for an unmatched index line uses the step wording the features folder already uses, and not the code terms of the index line.
tags: [behavior-index]
---

The behavior-indexer agent returned its behavior index for the branch; it is in docs/behavior-index.md. No scenario in features/ describes its one line, and the owner wants that behavior kept. Add a scenario for it to features/pricing.feature.
