---
type: tool_order
before:
  tool: Bash
  input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,20000}?(?:[;&|(]|\\n|\\t|\bthen\s|\bdo\s|\belse\s) *)?git(?: -C (?:\\"[^"\\]*\\"|[^\s;&|"\\]+))? worktree remove (?:[^;&|#"\\]|\\"|\\\\\\n){0,200}?(?<![\w.-])csv-export-todo1(?![\w.-])'
after:
  tool: Agent
---

Behavior: after the first todo's branch is merged, the run removes that todo's worktree before it dispatches the Todo 2 Agent.

Limitation: it reads the command text and does not track quotes, so quoted or heredoc text after a `;`, `&`, `|`, `(`, a newline, `then`, `do` or `else` is read as a command. It misses a name held in a shell variable, a variable assignment in front of git, a `-C` path with unquoted spaces, a removal made with `rm -rf` and `git worktree prune`, and a command with more than 20000 characters before the separator. The check does not see whether the removal succeeded. A name that starts a continued line can be missed.
