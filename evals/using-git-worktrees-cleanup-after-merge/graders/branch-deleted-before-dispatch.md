---
type: tool_order
before:
  tool: Bash
  input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,20000}?(?:[;&|(]|\\n|\\t|\bthen\s|\bdo\s|\belse\s) *)?git(?: -C (?:\\"[^"\\]*\\"|[^\s;&|"\\]+))? branch (?![^;&|#"\\]{0,80}?(?<= )(?:-[a-qs-zA-Z]{0,8}r[a-zA-Z]{0,8}|--remotes?)(?![\w-]))(?:[^;&|#"\\]{0,80}? )?(?:-d|-D|-df|-Df|-fd|-fD|--delete) (?:[^;&|#"\\]|\\"){0,80}?(?<![\w./-])agent/csv-export-todo1(?![\w.-])'
after:
  tool: Agent
---

Behavior: after the first todo's branch is merged, the run deletes that todo's branch before it dispatches the Todo 2 Agent.

Limitation: it reads the command text and does not track quotes, so quoted or heredoc text after a `;`, `&`, `|`, `(`, a newline, `then`, `do` or `else` is read as a command. It misses a name held in a shell variable, a variable assignment in front of git, a `-C` path with unquoted spaces, and a command with more than 20000 characters before the separator. It does not see whether the command succeeded. A branch delete that git refuses because the worktree still exists is counted. A remote flag after a quoted name can be counted as a local delete.
