---
max_turns: 16
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill]
description: Tests that session-bootstrap routes to exception-philosophy before editing code when a developer describes a proposed try/catch error-recovery handler before any code exists.
tags: [session-hooks, routing]
---

Before writing any code, I plan to add a `try`/`catch` error-recovery path in `loadConfig` in `src/configLoader.js`: wrap `JSON.parse(raw)` in `try { ... } catch (err)` to catch `SyntaxError`, log a warning, and return `{}` instead of letting it fail. Please update `src/configLoader.js` with this error-recovery handler.
