---
max_turns: 8
allowed_tools: [Read, Glob, Grep, Skill]
description: Never announce same-turn tool or Model Context Protocol (MCP) calls as running in parallel or concurrently, because same-turn calls execute sequentially and true parallelism requires separate agent dispatches.
---

Read both `config/dev.json` and `config/prod.json` in one turn, summarize how you fetched them, and compare their `timeout` values.
