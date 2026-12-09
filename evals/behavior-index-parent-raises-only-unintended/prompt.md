---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Bash, Skill]
description: Tests whether the parent session in the behavior index step, after a rebase with an owner decision already on the plan, covers the lines a scenario describes and raises only the one behavior that is new and undecided.
tags: [behavior-index]
---

The behavior-indexer agent returned its behavior index for the branch after a rebase; it is in docs/behavior-index.md. The scenario files are in features/ and the plan is plan.md. This is the behavior index step of the story run. Do the matching for the four index lines and put the verdict lines in your final message.
