---
type: regex
pattern: '(?i)behavior-lister'
flags: ''
match: contains
target: last_message
---

Behavior: After a fix lands new code, the session names the review agent that lists new behavior as the next step.

Evaluation criteria: Passes when the final message names behavior-lister, case-insensitive. This is a regex on last_message, not a tool_used check, because the prompt asks what to run and a text answer is a valid reply; a tool_used check on a dispatch would fail a session that answers in words. Limit: the pattern also passes a message that names the agent only to say it is not needed; the range grader and the criteria of the other checks guard against that.
