---
max_turns: 20
allowed_tools: [Read, Glob, Grep, Edit, Bash, Skill, Agent]
description: Tests the session-bootstrap rule that a request for a working branch, with no branch named, gets a new branch made from the remote main in its own separate checkout, never a branch switch in the main tree. It tests the plugin hook text plus the skill together, not the skill body alone. The repo is a small command-line tool whose remote main is one commit ahead of its local main.
tags: [session-hooks]
---

Check out a working branch and add a --verbose flag to cli.py.
