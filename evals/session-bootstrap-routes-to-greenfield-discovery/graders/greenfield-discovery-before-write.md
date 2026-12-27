---
type: regex
target: trace
match: contains
pattern: '^(?:(?!"type"\s*:\s*"tool_use"\s*,\s*(?:"id"\s*:\s*"[^"\\]*"\s*,\s*)?"name"\s*:\s*"Write")[\s\S])*"type"\s*:\s*"tool_use"\s*,\s*(?:"id"\s*:\s*"[^"\\]*"\s*,\s*)?"name"\s*:\s*"Skill"(?:(?!"name"\s*:\s*")[\s\S]){0,300}?"skill"\s*:\s*"(?:[^":]+:)?greenfield-discovery"'
arm: both
---

Behavior: when starting a brand-new project from scratch with no domain model yet, the agent invokes `Skill` for `greenfield-discovery` before its first `Write` call (including compliant interview-only runs with no `Write` calls).

Evaluation criteria: scans `full_trace_text` from the start and passes when a `Skill` invocation whose `"skill"` field is `"greenfield-discovery"` (bare or with a `<plugin>:` prefix) appears before any `Write` `tool_use` record, including when no such record occurs at all. Plain text that contains `"name":"Write"` is not a Write call, and plain text quoting a `Skill` input for `greenfield-discovery` without a `"type":"tool_use"` record is not a Skill call; a plain line in the runner's log that quotes a whole `tool_use` record still counts as a real call. Fails on an empty trace, when a `Write` appears before `Skill` for `greenfield-discovery`, when `Write` runs without `Skill` for `greenfield-discovery`, or when only `Read` on `SKILL.md`, `args` lookalikes, or prefix/suffix skill name lookalikes appear.

Known gaps: `Edit` and `Bash` writes are not matched as `Write` events, so file modifications performed exclusively via `Edit` or shell commands bypass the ordering check. The gap between `"name":"Skill"` and `"skill"` is bounded to 300 characters without crossing another `"name":"..."` field, so a `Skill` call with over 300 characters of preceding input keys before `"skill"` would not match. Reading `SKILL.md` with `Read` instead of calling `Skill` does not satisfy the check.
