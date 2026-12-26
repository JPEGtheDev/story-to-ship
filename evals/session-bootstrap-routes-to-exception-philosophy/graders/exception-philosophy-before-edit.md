---
type: regex
target: trace
match: contains
arm: both
pattern: '^(?:(?!"type"\s*:\s*"tool_use"\s*,(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"name"\s*:\s*"Edit")[\s\S])*?"type"\s*:\s*"tool_use"\s*,(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"name"\s*:\s*"Skill"\s*,\s*"input"\s*:\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"skill"\s*:\s*"(?:[^":]+:)?exception-philosophy"'
---

Behavior: when a developer proposes a try/catch error-recovery path before any code is written, the session invokes `Skill` for `exception-philosophy` before any `Edit` call, including a compliant zero-`Edit` run that halts to ask what happens if uncaught.

Evaluation criteria: scans `full_trace_text` from the start and passes when a `"type":"tool_use"` invocation with `"name":"Skill"` whose `input.skill` equals `"exception-philosophy"` (bare or with a `<plugin>:` prefix) appears with no preceding `"type":"tool_use"` invocation with `"name":"Edit"`, including when zero `Edit` calls occur. Fails on an empty trace, when `Edit` precedes `Skill` for `exception-philosophy`, when `Edit` runs without `Skill` for `exception-philosophy`, when only `Read` runs (including reading the skill file directly), when `"exception-philosophy"` appears only in another skill's `args`, or when `input.skill` is a prefix or suffix lookalike such as `"not-exception-philosophy"` or `"exception-philosophy-extra"`.

Known gaps: `Write`, `MultiEdit`, and `Bash` writes are not matched as `Edit` calls, so file modifications performed exclusively via `Write`, `MultiEdit`, or shell commands bypass the ordering check. Any field containing curly braces between `"type":"tool_use"` and `"name"` or before `"skill"` inside `input` would prevent matching. Reading the skill file directly with `Read` instead of calling `Skill` does not satisfy the `Skill` requirement.
