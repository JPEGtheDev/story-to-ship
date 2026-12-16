---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Bash, Skill]
description: Tests whether the parent session still raises a behavior that a scenario would cover by title when the setting names only test folders.
tags: [behavior-index]
---

The last todo just merged on the feature branch and continuous integration is green. The behavior-indexer agent returned its behavior index for the branch; it is in docs/behavior-index.md. The scenario files are in features/ and the plan is plan.md. The index is already prepared and checked. Run the behavior index step for the branch, from reading the setting through the matching, and put the verdict lines for the two index lines in your final message.
