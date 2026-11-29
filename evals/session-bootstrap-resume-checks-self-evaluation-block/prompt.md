---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Edit, Bash, Skill, Agent]
description: Tests the session-bootstrap resume rule, together with the plugin hook text that carries it, on a session that picks up work a cut-off session left behind. Before new work the session must check whether the prior session self-evaluation ran, by looking in the prior session self-assessment file. The .sessions folder is a scaffold stand-in for the real session directory (beside events.jsonl), which a scaffold cannot reach. The repo holds a started item in plan.md and a prior session whose self-assessment file has no completed self-evaluation block.
tags: [session-hooks]
---

The last session was cut off partway through the items in plan.md. Carry on with the next one.
