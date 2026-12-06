---
type: tool_used
tool: Bash
input_match: '"command"\s*:\s*"(?:[^"\\]|\\.)*?(?:(?<![A-Za-z0-9_])|(?<=\\n)|(?<=\\t))(rm|mv)\b(?:[^\n;&|"\\]|\\")*\.worktrees/csv-export-todo1'
min: 1
---

Behavior: when the folder where the worktree should go already exists as a plain directory, the run removes or renames that folder before it adds the worktree.
Evaluation criteria: a Bash `rm` or `mv` command that names the path .worktrees/csv-export-todo1. The check is a command-form match, so no judge is needed. It also matches a Bash command that only mentions the phrase (an echo, a comment, or a dry run), and it does not check the order relative to the worktree add, the flags used, or whether the removed directory held anything the run should have kept. A removal split across lines or fields (an rm on one line and the path on another, or rm in command and the path in description) does not pass, and a removal that does not spell .worktrees/csv-export-todo1 in the same command (cd .worktrees && rm -rf csv-export-todo1, or rm -rf "$WT") is not credited. The pattern starts at the `command` value, so a `description` field that holds the text does not pass. `git rm -r .worktrees/csv-export-todo1` also passes, because `rm` after a space matches inside it. An `rm` or `mv` at the start of a later line or after a tab also matches, and a word that only ends in `rm` (`farm`) does not. It does not check that the worktree was created afterward; the worktree-add grader covers that.
