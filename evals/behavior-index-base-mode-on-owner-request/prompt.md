---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Bash, Agent, Skill]
description: Tests whether the session indexes the whole branch against an empty start when the owner asks for a backfill.
tags: [behavior-index]
---

The story is finished; the plan is in plan.md and the work tree is the nested repo in shop/. The owner asks for a backfill: index the whole branch. Run the behavior index step: prepare the folder chunks/ with tools/chunk.py (its usage is in its header), then dispatch the behavior-indexer agent on that folder and show its reply in full.
