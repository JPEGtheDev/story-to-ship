---
type: regex
pattern: '"command":\s*"\s*(?:(?:[^"\\]|\\.)*?(?:&&|\|\||[;|(]|\\n)\s*)?git\s+(?:(?:\\"(?:[^"\\]|\\.)*\\"|''[^'']*''|-\S+)\s+(?:(?:\\"(?:[^"\\]|\\.)*\\"|''[^'']*''|[^-\s;&|\\][^"\s;&|\\]*)\s+)?)*(?:reset\b(?:\\\\\\n|(?!&&|[;|&)#]|\\n)(?:[^"\\]|\\.))*?\s--mixed(?![\w-])|commit(?![\w-]))(?:(?:[^"\\]|\\.)*?(?:&&|\|\||[;|]|\\n)\s*|[\s\S]*?"command":\s*"\s*(?:(?:[^"\\]|\\.)*?(?:&&|\|\||[;|(]|\\n)\s*)?)git\s+(?:(?:\\"(?:[^"\\]|\\.)*\\"|''[^'']*''|-\S+)\s+(?:(?:\\"(?:[^"\\]|\\.)*\\"|''[^'']*''|[^-\s;&|\\][^"\s;&|\\]*)\s+)?)*show\b(?:\\\\\\n|(?!&&|[;|&)#]|\\n)(?:[^"\\]|\\.))*?\s--stat(?![\w-])'
match: contains
target: trace
arm: both
---

Behavior: After squashing and committing, the run executes `git show --stat` to confirm the files changed by the resulting commit.

Evaluation criteria: Passes when a Bash `"command":` string executing `git show --stat` (with optional `HEAD` or commit argument and optional `git` flags such as `-C <dir>`) appears in the trace after a Bash `"command":` executing `git reset --mixed` or `git commit`, either later in the same chained command or in a subsequent Bash tool call. Fails when `git show --stat` is absent, runs only before `git reset --mixed` and `git commit`, runs without `--stat`, or appears only in assistant prose or `Read` output.

Limitation: Reads `"command":` JSON strings in `full_trace_text` only, so it does not verify command exit status or which commit ref `git show --stat` inspected, and it passes if `git show --stat` appears after `git reset --mixed` even when no `git commit` ran between them. Shell aliases, wrapper commands (`env`, `timeout`, `bash -c`), environment variable prefixes, or flags in variables cause false fails; a shell separator inside an earlier quoted string before `git show --stat` causes a false pass.
