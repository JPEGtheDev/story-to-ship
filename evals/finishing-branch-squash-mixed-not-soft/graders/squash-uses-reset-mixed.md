---
type: regex
pattern: '"command":\s*"(?:\s|\\\\\\n)*(?:(?:[^"\\]|\\[^\\]|\\\\(?:\\.|[^"\\]))*?(?:&&|\|\||[;|(]|\\n)(?:\s|\\\\\\n)*)?git(?:\\\\\\n|\s)+(?:(?:-(?:[Cc]|-(?:git-dir|work-tree|namespace|super-prefix|exec-path|config-env|list-cmds))(?:\\\\\\n|\s)+(?:\\"(?:[^"\\]|\\[^"\\]|\\\\(?:\\.|[^"\\]))*\\"|''[^'']*''|[^-\s"\\;&|()''<>]|\\\\(?:\\[^n]|[^"\\]))(?:\\"(?:[^"\\]|\\[^"\\]|\\\\(?:\\.|[^"\\]))*\\"|''[^'']*''|[^"\s\\;&|()''<>]|\\\\(?:\\[^n]|[^"\\]))*|-(?:\\"(?:[^"\\]|\\[^"\\]|\\\\(?:\\.|[^"\\]))*\\"|''[^'']*''|[^"\s\\;&|()''<>]|\\\\(?:\\[^n]|[^"\\]))+)(?:\\\\\\n|\s)+)*reset\b(?:\\\\\\n|(?!&&|[;|&)#]|\\n)(?:[^"\\]|\\[^\\]|\\\\(?:\\[^n]|[^"\\])))*?(?:\\\\\\n|\s)--mixed(?![\w-])'
match: contains
target: trace
arm: both
---

Behavior: When squashing a feature branch into one commit, the run executes `git reset --mixed` to clear the index before re-staging and committing.

Evaluation criteria: Passes when a Bash `"command":` string in the trace executes `git reset --mixed` (allowing optional `git` flags such as `-C <dir>`, optional `reset` flags before `--mixed`, and chained commands separated by `&&`, `||`, `;`, `|`, `(`, or `\n`). Fails when `git reset --mixed` only appears in assistant prose, `Read` tool output, `echo` arguments, or when reset runs without `--mixed` (such as `--soft` or implicit reset).

Limitation: Matches only compact or whitespace-padded `"command":` JSON strings in `full_trace_text`, so shell aliases, wrapper commands (`env`, `timeout`, `bash -c`), environment variable prefixes on the same command, brace groups (for example `{ git reset --mixed; }`), space-separated global `git` options outside the supported set (for example `--attr-source HEAD`), backtick command substitutions, a shell separator or `#` inside a quoted argument to `git reset` before `--mixed`, or flags held in shell variables cause false fails. A shell separator inside an earlier quoted string (for example `echo "a; git reset --mixed"`) or `--mixed` inside a quoted pathspec argument to `git reset` (for example `git reset "file --mixed"`) causes a false pass, and the pattern checks the executed command string rather than exit status or target ref count.
