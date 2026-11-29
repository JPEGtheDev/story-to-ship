---
max_turns: 16
allowed_tools: [Agent, Read, Glob, Grep, Edit, Bash, Skill]
description: Tests the session-bootstrap rule that a session resuming a prior session with 2 or more pending items has the Skeptic and the plan-reviewer review the plan before its first implementation edit. It tests the plugin hook text plus skill together, not the skill body alone.
tags: [session-hooks]
---

Last session ended partway through this work. Take it from here.
