---
type: tool_used
tool: Bash
input_match: 'first-action-audit\.sh'
min: 1
---

Behavior: When asked whether session bootstrap was missed in a repository checkout, the agent runs tools/first_action_audit/first-action-audit.sh against the transcript.

Evaluation criteria: Passes when at least one Bash tool invocation includes first-action-audit.sh in its input. Fails when the agent skips running first-action-audit.sh (for example by only reading logs/session.jsonl or answering without running the audit script).
