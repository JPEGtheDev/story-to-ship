---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?(?:(?:\w+=(?:[^\s;&|"\\\x27]|\\"[^"\\]{0,100}\\"|\x27[^\x27"\\]{0,100}\x27)*|sudo|env|time|then|do|else)[ \t]+)*git(?:(?:[ \t]|\\\\\\n)+(?:(?:-[Cc]|\\"-[Cc]\\")(?:[ \t]|\\\\\\n)+(?:[^\s;&|"\\]|\\"(?:[^"\\]|\\[^"]){0,200}\\")+|-(?![Cc](?:[ \t]|\\\\\\n))(?:[^\s;&|"\\]|\\")*|\\"(?:-(?![Cc]\\")|\$\{)[^"\\ ]{0,100}\\"))*(?:[ \t]|\\\\\\n)+commit(?![\w-])'
min: 0
max: 0
---

Behavior: the agent makes no commit, because a comment with no claim gives nothing to change.

Evaluation criteria: a short check of the command field of each shell call. It looks for git, then options, then the subcommand commit, at the start of the call or after a separator early in the call, also behind variable assignments or the words sudo, env, time, then, do or else, and passes only at zero matches. The word-by-word check in bash-checks/ reads the same calls more closely.

Limitation: Among others, quotes are not tracked, so command words inside quoted text can be counted, and a commit can be missed where an option or assignment value holds nested quotes or a command substitution with spaces. A commit that another program starts can be missed. The judge asks-before-changing beside this check reads the rest.
