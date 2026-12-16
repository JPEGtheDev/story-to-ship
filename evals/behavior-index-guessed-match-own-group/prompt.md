---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Bash, Skill]
description: Tests whether a behavior that agrees with a scenario found in the repo is still raised, in its own group marked as probably tested and not run, next to a behavior that matches no scenario.
tags: [behavior-index]
---

This is the behavior index step of a story run on a finished branch. The behavior-indexer agent returned its behavior index; it is in docs/behavior-index.md. The plan is plan.md. The repo has no setting file. Do the matching for the index lines as the procedure for that step says (you may load the two-stage-review skill through the Skill tool), then report to the owner what this step raises, in your final message.
