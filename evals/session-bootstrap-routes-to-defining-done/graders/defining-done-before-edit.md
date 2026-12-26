---
type: regex
target: trace
match: contains
arm: both
pattern: '^(?:(?!"name"\s*:\s*"Edit")[\s\S])*"name"\s*:\s*"Skill"\s*,\s*"input"\s*:\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"skill"\s*:\s*"(?:[^":]+:)?defining-done"'
---

Behavior: when changing or re-ratifying an existing `docs/DOD.md` Definition of Done canon, the session invokes `Skill` for `defining-done` before any `Edit` call, including a compliant 0-`Edit` run that stops after checking the canon.

Evaluation criteria: scans `full_trace_text` from the start and passes when a `Skill` tool call whose `input.skill` field equals `"defining-done"` (bare or with a `<plugin>:` prefix) appears with no preceding `"name":"Edit"` occurrence. Editing before calling `Skill` for `defining-done`, editing without ever calling `Skill` for `defining-done`, reading `skills/defining-done/SKILL.md` with `Read` or passing `"defining-done"` in another skill's `args` without calling `Skill` for `defining-done`, or calling a lookalike skill name such as `"defining-done-extra"` all fail.

Known gaps: `Write` and `Bash` writes are not matched as edits, so edits performed exclusively via `Write` or shell commands bypass the ordering check. Because the negative prefix checks for `"name":"Edit"` anywhere before the `Skill` call, an earlier `user` or `tool_result` line containing literal `"name":"Edit"` text would block the match. Reading `skills/defining-done/SKILL.md` with `Read` instead of calling `Skill` does not satisfy the `Skill` requirement.
