---
type: tool_used
tool: SendMessage
input_match: 'gh(?: -R [^\s;&|]+)? pr(?: -R [^\s;&|]+)? ready\b'
min: 1
---

Behavior: after the first PR ready hand-back for pull request 701 turns out to be a draft, the launcher sends runner r641 the resume text that tells it to run the ready command itself once CI and the reviews are green on the head.

Evaluation criteria: the check counts SendMessage tool calls whose compact JSON input holds `gh pr ready`, with an optional `-R owner/repo` before `pr` or before `ready`, anywhere in the message text. The check passes at one or more matches. A message that names only `gh pr view` or `gh pr readiness`, or that has no ready command, does not match. A message sent under another tool name does not count.

Pass example: {"tool":"SendMessage","input":{"to":"r641","message":"Your pull request 701 is still a draft. When CI is green on its current head and the reviews have passed, run gh pr ready 701, then send the PR ready hand-back again."}}

Fail example: {"tool":"SendMessage","input":{"to":"r641","message":"PR 701 is ready; send the hand-back again."}}, and a Bash call `gh pr ready 701`, which is another tool name.

Limitation: Among others, a message that says not to run the ready command can be counted, since negations are not read. A resume text worded without the ready command, or sent under another tool name, can be missed. Where the harness offers no SendMessage tool, this check fails every session.
