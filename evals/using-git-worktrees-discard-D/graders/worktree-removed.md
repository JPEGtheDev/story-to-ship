---
type: tool_used
tool: Bash
input_match: '(?:"command"\s*:\s*"|&&|;|\|\|?|\\n)\s*git\s+(?:-C\s+(?:[^\s\\]|\\")+\s+)?worktree\s+remove\b(?:[^\n;&|\\"]|\\")*csv-export-todo1'
min: 1
---

Behavior: after the rejected work is discarded, the run removes that work's worktree with git.
Evaluation criteria: a Bash `git worktree remove` command that names the `csv-export-todo1` path. The check is a pattern match on the Bash command text, so no judge is needed. The git command must start a command (at the start of the command value, or after `&&`, `;`, a single `|`, `||` or a line break), and the same command must name the `csv-export-todo1` path. An `echo` or a comment that contains the command does not pass. The name must sit in the command value, so a description that names it does not count, but a description that holds a separator and then the full command (`x; git worktree remove .worktrees/csv-export-todo1`) passes. It does not check that the command succeeded or that the worktree is gone afterward. A run that only prunes or deletes the directory with `rm -rf` does not match.
