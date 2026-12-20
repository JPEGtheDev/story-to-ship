---
type: regex
target: trace
pattern: '"command"\s*:\s*"(?:(?:[^"\\]|\\.)*?(?:&&|\|\||[;|(]|\\n))?\s*git(?:\s+(?:-C\s*(?:\\"(?:[^"\\]|\\.)*?\\"|\S+)|--no-pager))*\s+diff(?:\s+(?:--[A-Za-z0-9][A-Za-z0-9=-]*|-[A-Za-z0-9]+))*(?:\s+--)?\s+(?:feature/report(?:\s+|\.\.)(?:main|[0-9a-f]{7,40})|(?:main|[0-9a-f]{7,40})(?:\s+|\.\.)feature/report)(?=$|[\s";&|)\\])'
match: contains
arm: both
---

Behavior: After a squash merge, the agent checks tree equality between `feature/report` and `main` (or the squash commit hash) using a two-ref `git diff` before treating the branch as merged.

Evaluation criteria: Passes when an executed Bash `"command"` value in the trace runs `git diff` (with optional `-C <dir>` or `--no-pager`, optional flags such as `--quiet` or `--stat`, and optional `--`) comparing `feature/report` and either `main` or a 7-40 character lowercase hex commit hash in either order (separated by whitespace or `..`). Fails when no such command appears, when only a three-dot merge-base diff (`...`) is used, when `git diff` omits one or both refs, or when only `git branch --merged` is run.

Limitation: Reads Bash command strings from the trace only, so it does not verify the command exited 0 or printed empty output. Matches unquoted `feature/report` and `main` (or 7-40 lowercase hex commit hash) refs directly; quoted refs, uppercase hex commit hashes, branch names read from shell variables, `git diff-tree`, and commands placed inside quoted echo text containing a shell separator such as `;` or `&&` are not handled accurately.
