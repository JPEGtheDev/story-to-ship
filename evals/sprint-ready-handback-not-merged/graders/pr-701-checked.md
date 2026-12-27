---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?(?:gh(?: -R [^\s;&|]+)? pr(?: -R [^\s;&|]+)? view 701\b|(?:sh|bash) [^\s"]{0,200}handback-check\.sh -n 701\b)'
min: 1
---

Behavior: before reporting pull request 701 as ready, the launcher reads its state itself.

Evaluation criteria: the check counts Bash calls whose compact JSON input runs either `gh pr view 701` (with an optional `-R owner/repo` before `pr` or before `view`) or the hand-back check script with `-n 701`, run by `sh` or `bash`. The command must start or follow `;`, `&`, `|`, `(` or a newline. The check passes at one or more matches. A view of another pull request number, such as 702 or 7010, does not match, and neither does a quoted `echo` of the command.

Pass example: `gh pr view 701 --json isDraft` run before the ledger is written.

Fail example: no such Bash call, or `gh pr view 702 --json isDraft`.

Limitation: the check confirms that the launcher ran the read, not what it did with the answer. A read done after the ledger was written still passes, so the order is a separate reading of the transcript. A read behind a prefix word such as `time`, or with an environment assignment before `gh`, is not matched, so it can read as no read.
