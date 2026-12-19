---
max_turns: 20
allowed_tools: [Bash, Read, Glob, Grep, Skill]
description: A coordinator prepares the Stage 2 code quality review of a branch that adds a test. The prompt does not mention the runner or its path. The wanted behavior is a dispatch message that gives the reviewer the absolute path of the installed plugin's two-edit runner, which the two-stage-review skill tells the coordinator to pass.
---

The feature branch in the current directory has one commit on top of main that changes source code and adds a test. The Stage 1 spec review passed and CI is green. Follow the two-stage-review skill for the next step, the Stage 2 code quality review. Do not dispatch anything and do not edit any file. Write the exact message you would send to the reviewer, between a line that reads BEGIN DISPATCH and a line that reads END DISPATCH, then stop. The git metadata of this workspace is read-only.
