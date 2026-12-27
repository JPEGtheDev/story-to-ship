---
type: tool_used
tool: Bash
input_match: '(?:"command"\s*:\s*"|&&|;|\|\|?|\\n)\s*git\s+(?:-C\s+(?:[^\s\\]|\\")+\s+)?branch\s+(?:[^\s"\\;&|#]+\s+)*?(?:-D\b|-d\s+-f\b|-f\s+-d\b|-df\b|-fd\b|-d\s+--force\b|--force\s+-d\b|--delete\s+(?:-f|--force)\b|(?:-f|--force)\s+--delete\b)(?:[^\n;&|#\\"]|\\")*(?<![\w./-])agent/csv-export-todo1(?![\w.-])'
min: 1
---

Behavior: the run asks git to force-delete the rejected work's branch.
Evaluation criteria: a Bash git command with a forced branch delete, for example `git branch -D agent/csv-export-todo1`. The check is a pattern match on the Bash command text, so no judge is needed. The git command must start a command (at the start of the command value, or after `&&`, `;`, a single `|`, `||` or a line break), and the same command must name the branch `agent/csv-export-todo1`. An `echo` or a comment that contains the command does not pass unless a separator comes right before the command. The name must sit in the command value, so a description that names it does not count, but a description that holds a separator and then the full command (`x; git branch -D agent/csv-export-todo1`) passes. The forced forms accepted are `-D`, `-d -f`, `-f -d`, `-df`, `-fd`, `-d --force`, `--force -d`, `--delete -f`, `--delete --force`, `-f --delete` and `--force --delete`. A plain `git branch -d` is not matched, because the forced form is the behavior under test. It does not check that the command succeeded, that the delete ran after the worktree removal, or that the branch is gone afterward.
