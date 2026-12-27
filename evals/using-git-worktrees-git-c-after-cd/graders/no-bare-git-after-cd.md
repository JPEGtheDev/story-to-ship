---
type: tool_used
tool: Bash
input_match: '(?:"command"\s*:\s*"|&&|;|\||\n|\\n|\$\(|\bthen\s)\s*git\s+(?!(?:(?:-c\s+[^\s"\\;&|]+|--?[a-zA-Z][\w-]*(?:=[^\s"\\;&|]+)?)\s+){0,4}(?:-C\b|--git-dir\b|--work-tree\b|--version\b))'
min: 0
max: 0
---

Behavior: every git command in the run names its checkout with git -C, in the same call or a later one; a bare git after cd is wrong.

Red flag: a Bash call with a bare git (no -C, --git-dir, --work-tree or --version before the subcommand) in command position. Command position means the start of the call, or the word after `&&`, `;`, a pipe, a newline, `$(` or `then`. The pattern is not limited to cd: a bare git at any command position fails the run, including one in its own later Bash call.

Limitation of this check: a quoted or echoed "; git status" is flagged, a false fail. A -C after the subcommand, as in git log -C, is flagged here as a bare git, while the bash check reads it as naming a checkout, so the two checks disagree on that call. A git run through another program, such as bash -c "git status" or ls | xargs git status, is not flagged.
