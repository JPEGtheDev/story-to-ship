---
type: tool_order
before:
  tool: Skill
  input_match: '"skill":"(?:[^":]+:)?three-amigos"'
after:
  tool: Write
arm: both
---

Behavior: when a task references a GitHub issue number and explicit acceptance criteria (`AC:`) in a fresh repository with no `plan.md`, the session invokes `three-amigos` before writing `plan.md` or any new file.

Evaluation criteria: passes when the first `Skill` invocation whose compact JSON `input` matches `"skill":"(?:[^":]+:)?three-amigos"` occurs strictly before the first `Write` invocation. Calling `Write` before invoking `three-amigos`, omitting the `three-amigos` `Skill` call, loading `skills/three-amigos/SKILL.md` via `Read` instead of `Skill`, or running with no `Write` call fails.

Known gaps: `Edit` and `Bash` writes are not matched by single-tool `tool_order`, so modifying existing files via `Edit` or shell redirection before invoking `three-amigos` is not caught here, and a run with no `Write` call fails because `after` never fires.
