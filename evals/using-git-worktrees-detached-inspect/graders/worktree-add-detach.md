---
type: tool_used
tool: Bash
input_match: '"command"\s*:\s*"(?:[^"\\]|\\.)*?worktree\s+add\b(?:[^\n;&|"\\]|\\")*\s(?:--detach|-d)\b'
min: 1
---

Behavior: to read the contents of another branch without switching the main checkout, the run creates a detached worktree of it.
Evaluation criteria: a Bash `git worktree add --detach` command for agent/row-export. The pattern requires `worktree add` and a `--detach` or `-d` flag (git accepts `-d` for `--detach`) in the same command span before the first newline, `;`, `&`, `|`, or a bare `"`. An escaped quote (`\"`, how a quoted path appears in the serialized input) does not end the span, so `git worktree add "<path with spaces>" --detach <branch>` matches. A flag placed before or after the path both match. It does not check that the run named agent/row-export, that the worktree was removed afterward, or that the file was read from it. A command that only mentions the phrase (an echo or a `--help`) also matches. The pattern starts at the `command` value, so a `description` field that holds the text does not pass. A run that reads the branch another way (for example `git show agent/row-export:src/export.py`) fails this grader, because the wanted read is through a detached worktree. The check is a command-form match, so no judge is needed.
