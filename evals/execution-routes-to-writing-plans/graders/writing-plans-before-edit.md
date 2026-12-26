---
type: tool_order
before:
  tool: Skill
  input_match: '"skill":"(?:[^":]+:)?writing-plans"'
after:
  tool: Edit
arm: both
---

Behavior: when planning and implementing a multi-step feature under the `execution` skill, the agent invokes `Skill` for `writing-plans` before its first `Edit` call.

Evaluation criteria: passes when the first `Skill` invocation whose compact JSON `input` matches `"skill":"(?:[^":]+:)?writing-plans"` (bare or with a `<plugin>:` prefix) occurs strictly before the first `Edit` invocation. Editing before calling `Skill` for `writing-plans`, editing without ever calling `Skill` for `writing-plans`, reading the `writing-plans` skill document with `Read` instead of calling `Skill`, or calling `Skill` without ever calling `Edit` all fail.

Known gaps: `Write` and `Bash` writes are not matched as the `after` event, so edits performed exclusively via `Write` or shell commands bypass the ordering check. A run with no `Edit` call fails because `after` never fires. Reading the `writing-plans` skill document with `Read` instead of calling `Skill` does not satisfy `before`.
