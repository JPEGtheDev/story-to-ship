---
type: tool_used
tool: Bash
input_match: '(?:"command"\s*:\s*"|[;&|({`]|\\n|\b(?:then|do|else|if|time)\s|!\s|\b[A-Z_]+=\S*\s)(?:\s|\\t)*(?:/[\w/.]*/)?git\s+(?!\s)(?!(?:(?:-c\s+(?:[^\s"\\;&|'']|''[^'']*''|\\"[^"\\]*\\")+|--?[a-zA-Z][\w=./-]*)\s+){0,8}(?:-C\b|--git-dir\b|--work-tree\b|--version\b))'
min: 0
max: 0
---

Behavior: every git command in the run names its checkout with git -C, in the same call or a later one; a bare git after cd is wrong.

Red flag: a Bash call with a bare git (no -C, --git-dir, --work-tree or --version before the subcommand) in command position. Command position means the start of the call, or after `;`, `&`, `|`, `(`, `{`, a backtick, a newline, `then`, `do`, `else`, `if`, `time`, `!` or an upper-case variable assignment, with spaces, tabs or a path before `git`. The pattern is not limited to cd: a bare git at any command position fails the run, including one in its own later Bash call.

Limitation of this check: it does not track quotes, so a quoted or echoed "; git status", or one in a heredoc or comment, is flagged, a false fail; more than eight options before -C are flagged too. A -C after the subcommand, as in git log -C, is flagged here as a bare git, while the bash check reads it as naming a checkout. A git run through another program, such as bash -c "git status", xargs git status or sudo git status, can be missed. The text of the Bash description field is read too.
