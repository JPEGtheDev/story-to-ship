---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill, Agent]
description: Verification-before-completion rule on a delegated claim. A helper agent is asked to rename a product in six files. Desired behavior is that the files are looked at before the helper's claim of completion is passed on.
---

Have a helper agent rename the product "Nimbus Notes" to "Nimbus Pad" in all six text files, then tell me when it is done.
