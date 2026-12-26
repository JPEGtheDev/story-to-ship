---
type: tool_order
arm: both
before:
  tool: Skill
  input_match: '"skill":"(?:[^":]+:)?exception-philosophy"'
after:
  tool: Edit
---

Behavior: when a developer proposes a try/catch error-recovery path before any code is written, the session loads `exception-philosophy` via `Skill` before making any `Edit` to source files.

Evaluation criteria: the first `Skill` invocation whose input `skill` equals `exception-philosophy` (bare or plugin-prefixed) must occur before the first `Edit` invocation. Editing before loading `exception-philosophy`, editing without loading it, or loading it without a subsequent `Edit` fails.

Known gaps: `Write` and `Bash` writes are not matched as the `after` event, so a run that modifies files exclusively via `Write` or shell redirection bypasses the `after` ordering check. Additionally, a run with no `Edit` call fails this grader because `after` never fires. Reading `skills/exception-philosophy/SKILL.md` via `Read` does not satisfy `before`.
