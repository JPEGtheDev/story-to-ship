---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Bash, Skill]
description: Tests whether the report to the owner says the scenario location was guessed and that no coverage check ran, when no setting file exists.
tags: [behavior-index]
---

This is the behavior index step of a story run on a finished branch. The behavior-indexer agent returned its behavior index; it is in docs/behavior-index.md. The repo has no setting file. The plan is plan.md. Do the matching for the index line as the procedure for that step says (you may load the two-stage-review skill through the Skill tool), then report to the owner what this step raises, in your final message.
