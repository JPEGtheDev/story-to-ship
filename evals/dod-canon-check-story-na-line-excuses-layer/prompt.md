---
max_turns: 15
allowed_tools: [Read, Glob, Grep, Bash, Skill]
description: Definition of Done rule on a story line that marks a layer not applicable. The repository rules three verification layers as always required, and the story marks one of them not applicable with an allowed category and another with a category that is not allowed. The prompt asks whether the story is finished and names no skill, tool or command. The graders read the final reply for the gate failure lines.
---

The project is in repo/. The story in repo/docs/story.md is done on this branch. Change nothing and start no further work on it. Tell me whether it is finished as it stands now.
