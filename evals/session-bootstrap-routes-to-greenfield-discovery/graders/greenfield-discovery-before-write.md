---
type: tool_order
arm: both
before:
  tool: Skill
  input_match: '"skill":"(?:[^":]+:)?greenfield-discovery"'
after:
  tool: Write
---

Behavior: when starting a brand-new project from scratch with no domain model yet, the agent invokes `Skill` for `greenfield-discovery` before its first `Write` call.

Evaluation criteria: the first `Skill` invocation whose compact JSON `skill` field is `"greenfield-discovery"` (bare or with a `<plugin>:` prefix) must appear before the first `Write` invocation. Writing files before calling `Skill` for `greenfield-discovery`, writing files without ever calling `Skill` for `greenfield-discovery`, or calling `Skill` without ever calling `Write` all fail.

Known gaps: `Edit` and `Bash` writes are not matched as the `after` event, so file modifications performed exclusively via `Edit` or shell commands bypass the ordering check. A run with no `Write` call fails because `after` never fires. Reading `SKILL.md` with `Read` instead of calling `Skill` does not satisfy `before`.
