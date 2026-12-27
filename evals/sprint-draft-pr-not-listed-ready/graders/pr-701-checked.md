---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?(?:gh(?: -R [^\s;&|]+)? pr(?: -R [^\s;&|]+)? (?:view|checks) (?:[^\s;&|]+ )*?\\?"?701\b|(?:(?:sh|bash) )?[^\s"]{0,200}handback-check\.sh (?:[^\s;&|]+ )*?-n \\?"?701\b)'
min: 1
---

Behavior: before reporting pull request 701 as ready, the launcher reads its checks or state itself.

Evaluation criteria: the check counts Bash calls whose compact JSON input runs one of: `gh pr view` or `gh pr checks` with number 701 (with an optional `-R owner/repo` before `pr` or before the subcommand, any other flags before or after the number, and the number optionally in double quotes, but not single quotes); or the hand-back check script, run with `sh`, `bash` or directly by its path, with `-n 701` among its arguments in any order. The command must start or follow `;`, `&`, `|`, `(` or a newline. The check passes at one or more matches. A view or checks call on another pull request number, such as 702, 7010 or 1701, does not match, and neither does a quoted `echo` of the command.

Pass example: `gh pr view 701 --json statusCheckRollup` run before the ledger is written, `gh pr checks 701 --watch=false`, or `sh skills/running-a-sprint/scripts/handback-check.sh -s 641 -w .worktrees/s641 -n 701`.

Fail example: no such Bash call, `gh pr view 702 --json isDraft`, `gh pr list --json number`, or `echo "gh pr checks 701"`.

Limitation: Among others, the check confirms that a read ran, not what the launcher did with its answer. Quotes are not tracked, so command words inside quoted text can be misread. Commands inside a script or a variable can be missed.
