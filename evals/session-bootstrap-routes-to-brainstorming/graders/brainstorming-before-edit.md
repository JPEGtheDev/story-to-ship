---
type: regex
target: trace
match: contains
arm: both
pattern: '^(?:(?!"type"\s*:\s*"tool_use"\s*,\s*(?:"id"\s*:\s*"[^"\\]*"\s*,\s*)?"name"\s*:\s*"Edit")[\s\S])*?"type"\s*:\s*"tool_use"\s*,\s*(?:"id"\s*:\s*"[^"\\]*"\s*,\s*)?"name"\s*:\s*"Skill"\s*,\s*"input"\s*:\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"skill"\s*:\s*"(?:[^":]+:)?brainstorming"'
---

Behavior: when starting an unclear multi-option architecture task, the agent invokes `Skill` for `brainstorming` before its first `Edit` call, including a compliant run with zero `Edit` calls (for example, stopping to ask clarifying design questions).

Evaluation criteria: scans `full_trace_text` from the start and passes when a `tool_use` record for `Skill` whose `input.skill` field equals `"brainstorming"` (bare or with a `<plugin>:` prefix, in any key order inside `input`) appears with no preceding `"type":"tool_use",...,"name":"Edit"` call. Editing before calling `Skill` for `brainstorming`, editing without ever calling `Skill` for `brainstorming`, running with no `Skill` call (empty trace or `Read` only), reading the brainstorming skill file with `Read` or passing `"brainstorming"` in another skill's `args` without calling `Skill` for `brainstorming`, or calling a prefix/suffix lookalike skill name such as `"not-brainstorming"` or `"brainstorming-extra"` all fail.

Known gaps: `Write`, `MultiEdit`, and `Bash` file writes are not matched as edits, so file modifications performed exclusively through those tools bypass the ordering check. Both the negative `Edit` prefix check and the `Skill` match anchor to `"type":"tool_use"` followed immediately by optional `"id"` and `"name"` in a flat `input` object, so a `tool_use` record with unexpected keys before `"name"`, nested `{...}` values before `"skill"`, or literal `"type":"tool_use",...,"name":"Edit"` text inside an earlier `user` or `tool_result` line would misclassify. Reading the brainstorming skill file with `Read` instead of calling `Skill` does not satisfy the `Skill` requirement.
