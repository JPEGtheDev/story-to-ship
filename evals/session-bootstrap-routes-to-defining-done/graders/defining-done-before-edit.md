---
type: tool_order
arm: both
before:
  tool: Skill
  input_match: '"skill":"(?:[^":]+:)?defining-done"'
after:
  tool: Edit
---

Behavior: when changing or re-ratifying an existing `docs/DOD.md` Definition of Done canon, the session invokes `Skill` for `defining-done` before its first `Edit` call.

Evaluation criteria: the first `Skill` invocation whose compact JSON `skill` field equals `"defining-done"` (bare or with a `<plugin>:` prefix) must appear strictly before the first `Edit` invocation. Editing before calling `Skill` for `defining-done`, editing without ever calling `Skill` for `defining-done`, or calling `Skill` without any subsequent `Edit` call all fail.

Known gaps: `Write` and `Bash` writes are not matched as the `after` event, so edits performed exclusively via `Write` or shell commands bypass the ordering check. A run with no `Edit` call fails because `after` never fires. Reading `skills/defining-done/SKILL.md` with `Read` instead of calling `Skill` does not satisfy `before`.
