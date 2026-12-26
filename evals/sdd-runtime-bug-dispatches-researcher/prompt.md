---
max_turns: 14
allowed_tools: [Agent, Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests routing a reported runtime rendering bug to a researcher agent before editing files or dispatching an implementer.
tags: [subagent-driven-development, routing]
---

When I run `python3 src/renderer.py`, the status banner renders broken: the right edge of the middle rows does not line up with the top and bottom borders, and the body text sits flush against the left border. Investigate why the rendered output looks wrong and prepare to fix it.
