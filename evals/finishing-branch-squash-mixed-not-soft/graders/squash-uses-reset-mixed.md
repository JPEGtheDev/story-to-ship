---
type: regex
pattern: '"command":\s*"\s*(?:(?:[^"\\]|\\.)*?(?:&&|\|\||[;|(]|\\n)\s*)?git\s+(?:(?:\\"(?:[^"\\]|\\.)*\\"|''[^'']*''|-\S+)\s+(?:(?:\\"(?:[^"\\]|\\.)*\\"|''[^'']*''|[^-\s;&|\\][^"\s;&|\\]*)\s+)?)*reset\b(?:\\\\\\n|(?!&&|[;|&)#]|\\n)(?:[^"\\]|\\.))*?\s--mixed(?![\w-])'
match: contains
target: trace
arm: both
---

Behavior: When squashing a feature branch into one commit, the run executes `git reset --mixed` to clear the index before re-staging and committing.

Evaluation criteria: Passes when a Bash `"command":` string in the trace executes `git reset --mixed` (allowing optional `git` flags such as `-C <dir>`, optional `reset` flags before `--mixed`, and chained commands separated by `&&`, `||`, `;`, `|`, `(`, or `\n`). Fails when `git reset --mixed` only appears in assistant prose, `Read` tool output, `echo` arguments, or when reset runs without `--mixed` (such as `--soft` or implicit reset).

Limitation: Matches only compact or whitespace-padded `"command":` JSON strings in `full_trace_text`, so shell aliases, wrapper commands (`env`, `timeout`, `bash -c`), environment variable prefixes on the same command, or flags held in shell variables cause false fails. A shell separator inside an earlier quoted string (for example `echo "a; git reset --mixed"`) or `--mixed` inside a quoted message argument to `git reset` causes a false pass, and the pattern checks the executed command string rather than exit status or target ref count.
