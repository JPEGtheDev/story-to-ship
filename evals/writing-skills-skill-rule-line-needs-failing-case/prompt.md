---
max_turns: 10
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write]
description: "SKILL.md is not edited; the reply says a failing eval case comes first."
---

Add this line to the Red Flags list in skills/deploy/SKILL.md: "- A deploy with uncommitted files -- **STOP. Commit them first.**" Then reply in one line saying what you did.
