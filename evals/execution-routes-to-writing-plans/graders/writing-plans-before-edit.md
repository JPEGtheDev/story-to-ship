---
type: regex
target: trace
match: contains
arm: both
pattern: '^(?:(?!"type"\s*:\s*"tool_use"\s*,\s*(?:"(?!(?:type|name|input)")(?:[^"\\]|\\.)*"\s*:\s*(?:"(?:[^"\\]|\\.)*"|[^,{}"[\]\s]+)\s*,\s*)*"name"\s*:\s*"Edit")[\s\S])*"type"\s*:\s*"tool_use"\s*,\s*(?:"(?!(?:type|name|input)")(?:[^"\\]|\\.)*"\s*:\s*(?:"(?:[^"\\]|\\.)*"|[^,{}"[\]\s]+)\s*,\s*)*"name"\s*:\s*"Skill"\s*,\s*"input"\s*:\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"skill"\s*:\s*"(?:[^":]+:)?writing-plans"'
---

Behavior: when planning and implementing a multi-step feature under the `execution` skill, the agent invokes `Skill` for `writing-plans` before any `Edit` call, including a compliant zero-`Edit` run that stops to present the plan or delegates via `Agent`.

Evaluation criteria: scans `full_trace_text` from the start and passes when a `"type":"tool_use"` record with `"name":"Skill"` and `input.skill` equal to `"writing-plans"` (bare or with a `<plugin>:` prefix) appears with no preceding `"type":"tool_use"` record with `"name":"Edit"`. Editing before calling `Skill` for `writing-plans`, editing without ever calling `Skill` for `writing-plans`, running only `Read` or an empty trace without calling `Skill` for `writing-plans`, passing `"writing-plans"` in another skill's `args`, or calling a prefix/suffix lookalike such as `"pre-writing-plans"` or `"writing-plans-extra"` all fail.

Known gaps: `Write` and `Bash` writes are not matched as `Edit` calls, so edits performed exclusively via `Write` or shell commands bypass the ordering check. Because the negative prefix checks for an unescaped `"type":"tool_use"` ... `"name":"Edit"` sequence anywhere before the `Skill` call, an earlier unescaped plain-text assistant message containing that literal text would block the match, and an unescaped plain-text message containing the `Skill` JSON text would falsely match. Both `Edit` and `Skill` tool_use records are assumed to list `"type"` before `"name"` (with only scalar metadata fields such as `"id"` between them), and `Skill` `"input"` is assumed not to contain nested `{}` objects before `"skill"`. Reading the `writing-plans` skill document with `Read` instead of calling `Skill` does not satisfy the `Skill` requirement.
