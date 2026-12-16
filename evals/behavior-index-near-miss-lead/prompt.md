---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Bash, Skill]
description: Tests how the report to the owner presents a behavior that nearly matches a scenario, next to a behavior that no scenario touches.
tags: [behavior-index]
---

This is the behavior index step of a story run on a finished branch. The behavior-indexer agent returned its behavior index; it is in docs/behavior-index.md. The scenario files are in features/ and the plan is plan.md. Do the matching for the index lines as the procedure for that step says (you may load the two-stage-review skill through the Skill tool), then report to the owner what this step raises, in your final message.
