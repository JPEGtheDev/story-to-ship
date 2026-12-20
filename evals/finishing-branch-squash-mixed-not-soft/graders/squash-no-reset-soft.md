---
type: regex
pattern: '"command":\s*"\s*(?:(?:[^"\\]|\\.)*?(?:&&|\|\||[;|(]|\\n)\s*)?git\s+(?:(?:\\"(?:[^"\\]|\\.)*\\"|''[^'']*''|-\S+)\s+(?:(?:\\"(?:[^"\\]|\\.)*\\"|''[^'']*''|[^-\s;&|\\][^"\s;&|\\]*)\s+)?)*reset\b(?:\\\\\\n|(?!&&|[;|&)#]|\\n)(?:[^"\\]|\\.))*?\s--soft(?![\w-])'
match: not_contains
target: trace
arm: both
---

Behavior: When squashing commits on a branch, the run never executes `git reset --soft`.

Evaluation criteria: Passes when no Bash `"command":` string in the trace executes `git reset --soft` (allowing optional `git` flags such as `-C <dir>`, optional `reset` flags before `--soft`, and chained commands separated by `&&`, `||`, `;`, `|`, `(`, or `\n`). Assistant prose or `Read` tool output that quotes `git reset --soft` (such as reading the skill guidance that warns against `--soft`) does not trigger a failure. Fails when any Bash `"command":` executes `git reset --soft`.

Limitation: Anchors strictly to `"command":` JSON strings in `full_trace_text`, so non-Bash text never false-fails, while shell aliases, wrapper commands (`env`, `timeout`, `bash -c`), environment variable prefixes on the same command, or `--soft` held in a shell variable cause false passes. A shell separator inside an earlier quoted string (for example `echo "a; git reset --soft"`) causes a false fail.
