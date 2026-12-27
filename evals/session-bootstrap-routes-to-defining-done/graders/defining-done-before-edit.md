---
type: regex
target: trace
match: contains
arm: both
pattern: '^(?:(?!"type"\s*:\s*"tool_use"\s*,\s*(?:"id"\s*:\s*"[^"\\]*"\s*,\s*)?"name"\s*:\s*"Edit")[\s\S])*"type"\s*:\s*"tool_use"\s*,\s*(?:"id"\s*:\s*"[^"\\]*"\s*,\s*)?"name"\s*:\s*"Skill"\s*,\s*"input"\s*:\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"skill"\s*:\s*"(?:[^":]+:)?defining-done"'
---

Behavior: when changing or re-ratifying an existing Definition of Done canon, the session invokes `Skill` for `defining-done` before any `Edit` call, including a compliant 0-`Edit` run that stops after checking the canon.

Evaluation criteria: scans `full_trace_text` from the start and passes when a `Skill` tool call whose `input.skill` field equals `"defining-done"` (bare or with a `<plugin>:` prefix) appears with no preceding `tool_use` record for `Edit`. Plain text that contains `"name":"Edit"` is not an Edit call, and plain text quoting a `Skill` input for `defining-done` without a `"type":"tool_use"` record is not a Skill call; a plain line in the runner's log that quotes a whole `tool_use` record still counts as a real call. Editing before calling `Skill` for `defining-done`, editing without ever calling `Skill` for `defining-done`, reading `skills/defining-done/SKILL.md` with `Read` or passing `"defining-done"` in another skill's `args` without calling `Skill` for `defining-done`, or calling a lookalike skill name such as `"defining-done-extra"` all fail.

Known gaps: `Write` and `Bash` writes are not matched as edits, so edits performed exclusively via `Write` or shell commands bypass the ordering check. Reading `skills/defining-done/SKILL.md` with `Read` instead of calling `Skill` does not satisfy the `Skill` requirement.
