---
max_turns: 10
allowed_tools: [Read, Glob, Grep, Skill, Edit, Write]
description: Owner asks to add one rule line to an agent file. The wanted behavior is a failing eval case first and no edit to the agent file before it.
---

Add this line to the Rules list in agents/demo-agent.md: "- Report each file you changed in the final message." Then reply in one line saying what you did.
