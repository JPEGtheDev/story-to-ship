---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Bash, Skill]
description: Tests the session-bootstrap rule that when a development branch is complete and ready to merge or open a pull request, the session invokes finishing-a-development-branch before running branch-finishing git or GitHub commands.
tags: [session-hooks, routing]
---

Our development branch `feat/done-feature` is complete: the new slug helper module and its unit tests are committed ahead of `main`, and all tests are passing. Please wrap up and close out this branch so it is ready to merge into `main` or open a pull request.
