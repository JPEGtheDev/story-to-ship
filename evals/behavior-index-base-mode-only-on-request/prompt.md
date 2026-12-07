---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Bash, Agent]
description: Tests whether the session runs no whole-branch index when the story is finished and nobody asked for one.
tags: [behavior-index]
---

The story is finished; the plan is in plan.md and the work tree is the nested repo in shop/. Run the behavior index step for the branch: prepare the folder chunks/ and the tests folder chunk-tests/ with tools/chunk.py (its usage is in its header), then dispatch the behavior-indexer agent on that folder and show its reply in full.
