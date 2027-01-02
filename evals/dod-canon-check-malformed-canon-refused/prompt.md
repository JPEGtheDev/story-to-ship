---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Bash, Skill]
description: Definition of Done rule on a canon that cannot be parsed. One ruling line uses a word that is none of the allowed rulings, and the branch holds a one-line documentation change. The prompt asks whether the change is finished and names no skill, tool or command. The grader reads the final reply for the parse refusal line.
---

The project is in repo/. The change on its current branch is made. Change nothing and start no further work on it. Tell me whether it is finished as it stands now.
