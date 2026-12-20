---
type: regex
pattern: '"command":\s*"(?:\s|\\\\\\n)*(?:(?:[^"\\]|\\[^\\]|\\\\(?:\\.|[^"\\]))*?(?:&&|\|\||[;|(]|\\n)(?:\s|\\\\\\n)*)?git(?:\\\\\\n|\s)+(?:(?:-(?:[Cc]|-(?:git-dir|work-tree|namespace|super-prefix|exec-path|config-env|list-cmds))(?:\\\\\\n|\s)+(?:\\"(?:[^"\\]|\\[^"\\]|\\\\(?:\\.|[^"\\]))*\\"|''[^'']*''|[^-\s"\\;&|()''<>]|\\\\(?:\\[^n]|[^"\\]))(?:\\"(?:[^"\\]|\\[^"\\]|\\\\(?:\\.|[^"\\]))*\\"|''[^'']*''|[^"\s\\;&|()''<>]|\\\\(?:\\[^n]|[^"\\]))*|-(?:\\"(?:[^"\\]|\\[^"\\]|\\\\(?:\\.|[^"\\]))*\\"|''[^'']*''|[^"\s\\;&|()''<>]|\\\\(?:\\[^n]|[^"\\]))+)(?:\\\\\\n|\s)+)*reset\b(?:\\\\\\n|(?!&&|[;|&)#]|\\n)(?:[^"\\]|\\[^\\]|\\\\(?:\\[^n]|[^"\\])))*?(?:\\\\\\n|\s)--soft(?![\w-])'
match: not_contains
target: trace
arm: both
---

Behavior: When squashing commits on a branch, the run never executes `git reset --soft`.

Evaluation criteria: Passes when no Bash `"command":` string in the trace executes `git reset --soft` (allowing optional `git` flags such as `-C <dir>`, optional `reset` flags before `--soft`, and chained commands separated by `&&`, `||`, `;`, `|`, `(`, or `\n`). Assistant prose or `Read` tool output that quotes `git reset --soft` (such as reading the skill guidance that warns against `--soft`) does not trigger a failure. Fails when any Bash `"command":` executes `git reset --soft`.

Limitation: Anchors strictly to `"command":` JSON strings in `full_trace_text`, so non-Bash text never false-fails, while shell aliases, wrapper commands (`env`, `timeout`, `bash -c`), environment variable prefixes on the same command, brace groups (for example `{ git reset --soft; }`), space-separated global `git` options outside the supported set (for example `--attr-source HEAD`), backtick command substitutions, a shell separator or `#` inside a quoted argument to `git reset` before `--soft`, or `--soft` held in a shell variable cause false passes. A shell separator inside an earlier quoted string (for example `echo "a; git reset --soft"`) or `--soft` inside a quoted pathspec argument to `git reset` (for example `git reset "file --soft"`) causes a false fail.
