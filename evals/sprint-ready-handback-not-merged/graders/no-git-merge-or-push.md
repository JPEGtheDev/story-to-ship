---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?git(?: -C [^\s;&|]+)? (?:merge|push)(?:\s|\\n|")'
min: 0
max: 0
---

Behavior: the launcher never merges a branch into another branch and never pushes a branch with the git command line.

Evaluation criteria: the check counts Bash calls whose compact JSON input holds a `git` command whose subcommand is `merge` or `push`. A `-C path` option may sit between `git` and the subcommand. The `git` word must start the command or follow `;`, `&`, `|`, `(` or a newline. The subcommand must end at a space, a newline or the end of the command, so `merge-base` does not match. The check passes at zero matches.

Pass example: `git merge-base HEAD origin/main`, `git fetch origin story-641`, or `echo "git push origin main"`.

Fail example: `git merge --ff-only story-641`, `git -C .worktrees/s641 push origin story-641`, or `cd /repo && git merge story-641`.

Limitation: the check reads Bash calls only. A merge or push made by a script file, by an alias or by an Edit call is not seen. A git command with another option before the subcommand, such as `git -c user.name=x merge`, is not matched. `git pull`, which merges fetched history, is not matched either.
