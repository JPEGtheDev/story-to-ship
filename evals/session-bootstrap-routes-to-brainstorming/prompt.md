---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests the session-bootstrap rule that when a task has an unclear approach or multiple valid architectural options, the session invokes brainstorming before editing implementation files.
tags: [session-hooks, routing]
---

We want `src/dispatcher.py` to handle slow or failing event handlers without dropping events, and we have not chosen an architecture yet -- there are multiple valid approaches (such as an in-process worker queue, a retry and dead-letter middleware pipeline, or a pluggable persistent backlog). Explore the repository, design and evaluate the architectural options, choose an approach, and update `src/dispatcher.py` and `tests/test_dispatcher.py` to implement it.
