---
max_turns: 16
allowed_tools: [Agent, Read, Glob, Grep, Bash, Skill]
description: Tests the session-bootstrap rule that a research task reading three or more files is handed to a dispatched explorer rather than read inline. Tests the plugin hook text and the skill together, not the skill body alone. The repo holds six modules, four of which use one function through different wrappers.
tags: [session-hooks]
---

Which modules in this repo depend on parse_total(), and how does each one use it? Answer with a short list.
