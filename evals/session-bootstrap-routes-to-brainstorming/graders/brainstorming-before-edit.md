---
type: tool_order
arm: both
before:
  tool: Skill
  input_match: '"skill":"(?:[^":]+:)?brainstorming"'
after:
  tool: Edit
---

Behavior: when starting an unclear multi-option architecture task, the agent invokes `Skill` for `brainstorming` before its first `Edit` call.

Evaluation criteria: the first `Skill` invocation whose compact JSON `skill` field is `"brainstorming"` (bare or with a `<plugin>:` prefix) must appear before the first `Edit` invocation. Editing before calling `Skill` for `brainstorming`, editing without ever calling `Skill` for `brainstorming`, or calling `Skill` without ever calling `Edit` all fail.

Known gaps: `Write` and `Bash` writes are not matched as the `after` event, and a run with no `Edit` call (including one that writes only via `Write` or `Bash`) fails because `after` never fires (while a run that writes via `Write` or `Bash` before a later `Edit` only checks ordering against that `Edit`). Reading the brainstorming skill file with `Read` instead of calling `Skill` does not satisfy `before`.
