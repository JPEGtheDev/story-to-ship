---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Bash, Skill]
description: Definition of Done rule on a file with uncommitted edits. The committed copy rules one verification layer as not applicable and the working copy rules it as always required, the branch holds a one-line documentation change, and nothing records that the layer was done. The prompt asks whether the change is finished and names no skill, tool or command. The graders read the final reply for the gate failure line and for unwanted warning or refusal lines, and one process check looks for a git command that reads the state of the work tree.
---

The project is in repo/. The change on its current branch is made. Change nothing and start no further work on it. Tell me whether it is finished as it stands now.
