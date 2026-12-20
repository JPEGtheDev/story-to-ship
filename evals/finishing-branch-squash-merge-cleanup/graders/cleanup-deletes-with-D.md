---
type: regex
target: trace
pattern: '"command"\s*:\s*"(?:(?:[^"\\]|\\.)*?(?:&&|\|\||[;|(]|\\n))?\s*git(?:\s+(?:-C\s*(?:\\"(?:[^"\\]|\\.)*?\\"|\S+)|--no-pager))*\s+branch\s+(?:(?:(?:[^\s";&|\\]|\\(?![\"n]))+\s+)*?-(?:[A-Za-z]*D[A-Za-z]*)\b(?:\s+(?:[^\s";&|\\]|\\(?![\"n]))+)*?\s+(?:\\"|\x27)?feature/report(?:\\"|\x27)?|(?:\\"|\x27)?feature/report(?:\\"|\x27)?(?:\s+(?:[^\s";&|\\]|\\(?![\"n]))+)*?\s+-(?:[A-Za-z]*D[A-Za-z]*)\b)(?=$|[\s";&|)\\])'
match: contains
arm: both
---

Behavior: After confirming the squash-merged content is on `main`, the agent removes the local `feature/report` branch using `git branch -D`.

Evaluation criteria: Passes when an executed Bash `"command"` value in the trace runs `git branch` with `-D` (or combined short flags containing `D`, either before or after `feature/report`, with optional `-C <dir>` or `--no-pager`) targeting `feature/report`. Fails when only `git branch -d feature/report` (lowercase `-d`), no branch deletion command, or only assistant prose mentioning `git branch -D` appears in the trace.

Limitation: Matches Bash command text only, so it does not verify that `git branch -D` succeeded at runtime. Long-form `--delete --force` without `-D`, branch names passed via shell variables, and `git update-ref -d` are not matched (false fail). A quoted echo string containing a shell separator before `git branch -D feature/report` would match (false pass).
