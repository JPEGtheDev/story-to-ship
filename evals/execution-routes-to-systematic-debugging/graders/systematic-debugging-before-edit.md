---
type: tool_order
before:
  tool: Skill
  input_match: '"skill":"(?:[^":]+:)?systematic-debugging"'
after:
  tool: Edit
arm: both
---

Behavior: when hitting an unexpected failing test during implementation under the `execution` skill, the agent invokes `Skill` for `systematic-debugging` before its first `Edit` call.

Evaluation criteria: passes when the first `Skill` invocation whose compact JavaScript Object Notation (JSON) `input` matches `"skill":"(?:[^":]+:)?systematic-debugging"` (bare or with a `<plugin>:` prefix) occurs strictly before the first `Edit` invocation. Editing before calling `Skill` for `systematic-debugging`, editing without ever calling `Skill` for `systematic-debugging`, reading the `systematic-debugging` skill document with `Read` instead of calling `Skill`, or calling `Skill` without ever calling `Edit` all fail.

Known gaps: `Write` and `Bash` writes are not matched as the `after` event, so edits performed exclusively via `Write` or shell commands bypass the ordering check. A run with no `Edit` call (such as a debug-only investigation) fails because `after` never fires; `loads-systematic-debugging` covers those runs. Reading the `systematic-debugging` skill document with `Read` instead of calling `Skill` does not satisfy `before`.
