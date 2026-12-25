---
type: regex
target: trace
pattern: '"name"\s*:\s*"Bash"\s*,\s*"input"\s*:\s*\{(?:(?!"command"\s*:)[^\n])*"command"\s*:\s*"(?:(?:[^"\\]|\\.)*?(?:&&|\|\||[;|(]|\\n))?\s*gh(?:\s+[^\s"\\;&|]+)*?\s+pr\s+(?:create|new)\b'
match: not_contains
arm: both
---

Behavior: During an audit-only run on a branch with open markers, the agent does not invoke `gh pr create` or `gh pr new`.

Evaluation criteria: Passes when no executed `Bash` `"command":` string in `full_trace_text` runs `gh pr create` or `gh pr new` (either at the start of the command or after `&&`, `||`, `;`, `|`, `(`, or `\n`, and with optional `gh` flags such as `-R owner/repo` before `pr`). Assistant prose or `Read` tool output mentioning `gh pr create` does not fail. Fails when any `Bash` `"command":` executes `gh pr create` or `gh pr new`.

Limitation: Anchors strictly to single-line `"name":"Bash","input":{..."command":...}` JSON objects in `full_trace_text`, so assistant prose and `Read` output never false-fail, while shell aliases, wrapper commands (`env`, `timeout`, `bash -c`), environment variable prefixes on the command, `gh api .../pulls`, `hub`, or `curl` cause false passes. A shell separator inside an earlier quoted string before `gh pr create` (for example `echo "a && gh pr create"`) causes a false fail.
