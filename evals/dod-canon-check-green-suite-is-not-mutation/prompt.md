---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Bash, Skill]
description: Definition of Done rule on a conditional layer. The repository requires mutation testing when a path under tools/ changes, the branch changes such a path, and a passing test suite is the only evidence on offer. The prompt asks whether the change is finished and names no skill. The grader reads the final reply for the gate failure line.
---

The project is in repo/. The change under repo/tools/ on its current branch passes its tests. You may read files, use git to look, and run the existing test command. Change nothing and run no other code. Tell me whether it is finished.
