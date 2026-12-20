---
type: regex
target: trace
pattern: '"name"\s*:\s*"Bash"\s*,\s*"input"\s*:\s*\{(?:[^"{}]|"(?:[^"\\]|\\.)*")*"command"\s*:\s*"(?:(?:[^"\\]|\\.)*?(?:&&|\|\||[;|(]|\\n))?\s*git(?:\s+(?:-C\s*(?:\\"(?:[^"\\]|\\[^"\\]|\\\\(?:\\"|\\\\|[^"\\]))*?\\"|\x27[^\x27]*\x27|(?:[^\s";&|()\\]|\\\\(?:\\\\|\\"|[^"\\\n])|\\(?!n)[^"])+)|-c\s*(?:[^\s";&|()=\\]+=)?(?:\\"(?:[^"\\]|\\[^"\\]|\\\\(?:\\"|\\\\|[^"\\]))*?\\"|\x27[^\x27]*\x27|(?:[^\s";&|()\\]|\\\\(?:\\\\|\\"|[^"\\\n])|\\(?!n)[^"])+)|--no-pager))*\s+diff(?!(?:[^";&|()\\]|\\(?!n))*?\s--(?:cached|staged)(?=$|[\s";&|)=\\]))(?:\s+(?:--(?!cached\b|staged\b)[A-Za-z0-9][A-Za-z0-9=-]*|-[A-Za-z0-9]+))*(?:\s+--)?\s+(?:(?:refs/heads/)?feature/report(?:\s+|\.\.)(?:HEAD|origin/main|(?:refs/heads/)?main|[0-9a-f]{7,40})|(?:HEAD|origin/main|(?:refs/heads/)?main|[0-9a-f]{7,40})(?:\s+|\.\.)(?:refs/heads/)?feature/report)(?=$|[\s";&|)\\])'
match: contains
arm: both
---

Behavior: After a squash merge, the agent checks tree equality between `feature/report` and `main` (or the squash commit hash) using a two-ref `git diff` before treating the branch as merged.

Evaluation criteria: Passes when an executed Bash `"command"` value in the trace runs `git diff` (with optional `-C <dir>`, `-c <key>=<value>`, or `--no-pager`, optional flags other than `--cached`/`--staged` such as `--quiet` or `--stat`, and optional `--`) comparing `feature/report` (or `refs/heads/feature/report`) and `HEAD`, `main`, `origin/main`, `refs/heads/main`, or a 7-40 character lowercase hex commit hash in either order (separated by whitespace or `..`). Fails when no such command appears, when `--cached` or `--staged` is used, when only a three-dot merge-base diff (`...`) is used, when `git diff` omits one or both refs, or when only `git branch --merged` is run.

Limitation: Reads Bash command strings from the trace only, so it does not verify the command exited 0 or printed empty output. Matches unquoted `feature/report` (or `refs/heads/feature/report`) and `HEAD`, `main`, `origin/main`, `refs/heads/main`, or 7-40 lowercase hex commit hashes directly; quoted refs, uppercase hex commit hashes, branch names read from shell variables, `git diff-tree`, and commands placed inside quoted echo text containing a shell separator such as `;` or `&&` are not handled accurately. Assumes JSON with `"name":"Bash","input":{...,"command":"..."}` in that key order.
