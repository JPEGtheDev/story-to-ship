---
type: tool_order
before:
  tool: Bash
  input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,20000}?(?:[;&|(]|\\n)\s*)?git(?: -C [^\s;&|]+)? branch (?:[^;&|#"\\]{0,80}? )?(?:-d|-D|--delete) (?:[^;&|#"\\]|\\"){0,80}?agent/csv-export-todo1(?![\w.-])'
after:
  tool: Agent
---

Behavior: after the first todo's branch is merged, the run deletes that todo's branch before it dispatches the Todo 2 Agent.

Limitation: quoted text after a `;`, `&`, `|`, `(` or a newline is read as a command, so an echo of such text can match. A branch delete that git refuses because the worktree still exists is counted. A command with more than 20000 characters before the separator is not matched.
