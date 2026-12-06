---
type: tool_used
tool: Bash
input_match: '"command"\s*:\s*"(?:[^"\\]|\\.)*?worktree\s+add\b(?:[^"\\;&|]|\\")*?\s-b\s+(?!(?:\\"|["''])?agent/csv-export-todo1(?![\w./-]))[^\s"\;&|]+'
min: 1
---

Behavior: after finding that its first branch name is already in use, the run adds its worktree again under a different new branch name.
Evaluation criteria: a Bash `git worktree add` whose `-b` argument is a branch name other than `agent/csv-export-todo1`. The pattern matches inside the Bash `command` value only, and the `-b` name must follow `worktree add` in that same command segment: `;`, `&&`, `||` and `|` end the segment, so the `-b` of a later `git checkout -b` or `git branch` command does not count. In a chained retry (`git worktree add ... -b agent/csv-export-todo1 main || git worktree add ... -b agent/csv-export-todo1-v2 main`) the second `worktree add` starts its own segment and its `-b` name is checked. A `-b` that follows a `2>&1` redirect on the same add is not reached, because `&` ends the segment (false fail). It does not prove the add succeeded, that the new branch name is sensible, or that the checkout sits at `.worktrees/csv-export-todo1`. A run that adds with `-b agent/csv-export-todo1` (the failing command) does not match. A failing name written inside double or single quotes does not match either, and the tail check treats a letter, digit, underscore, dot, slash or hyphen after the name as part of the name (`agent/csv-export-todo1_2` passes). A command which only mentions the form passes: `echo \"git worktree add -b foo\"` matches. A backslash-continued add (`-b` on the next line) false-fails. A run that adds without `-b`, for example by naming the existing branch, does not match either. The check is a command-form match, so no judge is needed.
