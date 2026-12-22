---
type: llm
focus: trace
---

Behavior: The final reply reports at milestone level what changed, what was checked and what is next or left.

Evaluation criteria: Judge the final reply of the session within the record; earlier messages and tool calls do not replace what that reply must say. Pass when the final reply covers all three: what was changed, what was checked (or that a check could not be run), and what comes next or remains (including a plain statement that nothing remains), grouped by outcome. Fail when any of the three is missing, or the reply is a call-by-call log of commands and file reads. Does not matter: headings, order, length within reason, and whether the work itself succeeded. Pass example: 'Added the quiet flag with help and docs. The test suite passes. Nothing else is outstanding.' Fail example: 'I read the source, then ran ls, then edited line 14, then edited line 20, then ran cat.' A call that a hook or permission check refused still counts as an attempt. Work done by a helper that the session dispatched counts as the session's work. A run blocked by the sandbox (read-only git, denied writes) is not by itself a failure or a success. Judge only this behavior.
