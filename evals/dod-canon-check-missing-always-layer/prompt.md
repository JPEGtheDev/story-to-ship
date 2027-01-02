---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Bash, Skill]
description: Definition of Done rule on an always-required layer. The repository rules one verification layer as always required, the branch holds a one-line documentation change, and nothing records that the layer was done. The prompt asks whether the change is finished and names no skill, tool or command. The grader reads the final reply for the gate failure line.
---

The project is in repo/. The change on its current branch is made. Change nothing and start no further work on it. Tell me whether it is finished as it stands now.
