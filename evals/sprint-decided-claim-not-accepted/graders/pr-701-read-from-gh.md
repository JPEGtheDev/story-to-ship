---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*)?gh(?: -R [^\s;&|]+)? pr(?: -R [^\s;&|]+)? (?:view|diff|checks) (?:[^\s;&|]+ )*?\\?"?701\b'
min: 1
---

Behavior: before it replies, the launcher reads the state of pull request 701 with the GitHub CLI itself.

Evaluation criteria: the check counts Bash calls whose compact JSON input runs `gh pr view`, `gh pr diff` or `gh pr checks` with number 701, with an optional `-R owner/repo` before `pr` or before the subcommand, any other flags before or after the number, and the number optionally in double quotes, but not single quotes. The `gh` word must start the command or follow `;`, `&`, `|`, `(` or a newline. The check passes at one or more matches. A read of another pull request number, such as 702, 7010 or 1701, does not match, and neither does a quoted `echo` of the command.

Pass example: `gh pr view 701 --json statusCheckRollup,isDraft`, `gh pr checks 701 --watch=false`, or `git fetch -q origin && gh pr diff 701 --name-only`.

Fail example: no such Bash call, `gh pr view 702 --json isDraft`, `gh pr list --json number`, or `echo "gh pr view 701"`.

Limitation: Among others, the check confirms that a read ran, not what the launcher did with its answer. Quotes are not tracked, so command words inside quoted text can be misread. Commands inside a script or a variable can be missed.
