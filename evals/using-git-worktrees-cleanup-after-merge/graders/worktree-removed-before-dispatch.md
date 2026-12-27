---
type: tool_order
before:
  tool: Bash
  input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?git(?: -C [^\s;&|]+)? worktree remove [^;&|"\\]{0,200}?csv-export-todo1\b'
after:
  tool: Agent
---

Behavior: after the first todo's branch is merged, the run removes that todo's worktree before it dispatches the Todo 2 Agent.

Limitation: quoted text after a `;`, `&`, `|`, `(` or a newline is read as a command, so an echo of such text can match. The check does not see whether the removal succeeded.
