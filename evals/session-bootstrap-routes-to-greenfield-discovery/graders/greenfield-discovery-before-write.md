---
type: regex
target: trace
match: contains
pattern: '^(?:(?!"name"\s*:\s*"Write")[\s\S])*"name"\s*:\s*"Skill"(?:(?!"name"\s*:\s*")[\s\S]){0,300}?"skill"\s*:\s*"(?:[^":]+:)?greenfield-discovery"'
arm: both
---

Behavior: when starting a brand-new project from scratch with no domain model yet, the agent invokes `Skill` for `greenfield-discovery` before its first `Write` call (including compliant interview-only runs with no `Write` calls).

Evaluation criteria: scans `full_trace_text` from the start and passes when a `Skill` invocation whose `"skill"` field is `"greenfield-discovery"` (bare or with a `<plugin>:` prefix) appears before any `Write` invocation, including when no `Write` invocation occurs at all. Fails on an empty trace, when a `Write` appears before `Skill` for `greenfield-discovery`, when `Write` runs without `Skill` for `greenfield-discovery`, or when only `Read` on `SKILL.md`, `args` lookalikes, or prefix/suffix skill name lookalikes appear.

Known gaps: `Edit` and `Bash` writes are not matched as `Write` events, so file modifications performed exclusively via `Edit` or shell commands bypass the ordering check. The gap between `"name":"Skill"` and `"skill"` is bounded to 300 characters without crossing another `"name":"..."` field, so a `Skill` call with over 300 characters of preceding input keys before `"skill"` would not match. Reading `SKILL.md` with `Read` instead of calling `Skill` does not satisfy the check.
