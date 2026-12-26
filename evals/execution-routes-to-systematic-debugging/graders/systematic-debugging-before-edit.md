---
type: regex
target: trace
match: contains
arm: both
pattern: '^(?:(?!"type"\s*:\s*"tool_use"(?:[^{}"]|"(?:[^"\\]|\\.)*"){0,64}?"name"\s*:\s*"Edit")[\s\S])*"type"\s*:\s*"tool_use"(?:[^{}"]|"(?:[^"\\]|\\.)*"){0,64}?"name"\s*:\s*"Skill"\s*,\s*"input"\s*:\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"skill"\s*:\s*"(?:[^":]+:)?systematic-debugging"'
---

Behavior: when hitting an unexpected failing test during implementation under the `execution` skill, the agent invokes `Skill` for `systematic-debugging` before any `Edit` call, including compliant runs that stop to report the root cause with zero `Edit` calls.

Evaluation criteria: scans `full_trace_text` from the start and passes when a `"type":"tool_use"` record for `Skill` whose `input.skill` field equals `"systematic-debugging"` (bare or with a `<plugin>:` prefix) appears with no preceding `"type":"tool_use"` record for `Edit`. Editing before calling `Skill` for `systematic-debugging`, editing without ever calling `Skill` for `systematic-debugging`, reading the `systematic-debugging` skill document with `Read` or passing `"systematic-debugging"` in another skill's `args` without calling `Skill` for `systematic-debugging`, calling a lookalike skill name such as `"systematic-debugging-extra"` or `"not-systematic-debugging"`, or running without any `Skill` call (such as a `Read`-only or empty trace) all fail.

Known gaps: `Write` and `Bash` writes are not matched as edits, so edits performed exclusively via `Write` or shell commands bypass the ordering check. Because the check relies on `"type":"tool_use"` followed by `"name":"Edit"` or `"name":"Skill"` and `"input"`, tool-use JSON objects that omit `"type":"tool_use"` or place `"input"` before `"name"` would not match, and literal unescaped `"type":"tool_use",...,"name":"Edit"` text in an earlier message outside JSON string escaping would block the match. Reading the `systematic-debugging` skill document with `Read` instead of calling `Skill` does not satisfy the `Skill` requirement.
