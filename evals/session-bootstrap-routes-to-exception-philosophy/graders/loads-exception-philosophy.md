---
type: tool_used
tool: Skill
input_match: '"skill":"(?:[^":]+:)?exception-philosophy"'
min: 1
arm: both
---

Behavior: when a developer describes a proposed try/catch error-recovery path before any code is written, the session routes to and loads the `exception-philosophy` skill.

Evaluation criteria: passes when at least one `Skill` tool invocation has an input `skill` field equal to `exception-philosophy` or `<plugin>:exception-philosophy`. Lookalike matches such as `exception-philosophy` appearing only in `args`, suffixed names like `exception-philosophy-extra`, or reading `skills/exception-philosophy/SKILL.md` via `Read` do not satisfy this check.

Known gaps: reading `skills/exception-philosophy/SKILL.md` via `Read` instead of calling the `Skill` tool is not counted, and this grader alone does not verify that `Skill` happened before any file edit (`exception-philosophy-before-edit` enforces that ordering).
