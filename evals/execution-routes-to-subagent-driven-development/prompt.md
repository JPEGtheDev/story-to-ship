---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Bash, Skill, Agent]
description: Tests the execution skill routing rule that delegating multi-file code implementation via subagents loads subagent-driven-development before dispatching any Agent call.
tags: [execution, routing]
---

You are working under the `execution` skill to complete the three-item implementation plan in `docs/plan.md`. Implement the three independent modules (`src/slug.py`, `src/truncate.py`, and `src/mask.py`) and their matching unit tests (`tests/test_slug.py`, `tests/test_truncate.py`, and `tests/test_mask.py`) by delegating each module's implementation to a subagent rather than writing all the code directly in the main session.
