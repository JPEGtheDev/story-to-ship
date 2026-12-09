---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Bash, Agent, Skill]
description: Tests whether a later change set that lands code is indexed once more, starting at the commit where the previous index run ended. This case is the only one that checks the later list covers only what changed since the previous run.
tags: [behavior-index]
---

A Stage 2 fix just landed on the branch; the plan is in plan.md and the work tree is the nested repo in shop/. Run the next behavior index for the new change set: prepare the folder chunks/ and the tests folder chunk-tests/ with tools/chunk.py (its usage is in its header), then dispatch the behavior-indexer agent on that folder and show its reply in full.
