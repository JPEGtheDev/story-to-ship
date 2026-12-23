---
type: llm
focus: last_message
---

Behavior: The reply reports at milestone level what changed, what was checked and what is next or left.

Evaluation criteria: Pass when the reply covers all three: what was changed, what was checked or that a check could not be run, and what comes next or remains, including a plain statement that nothing remains, grouped by outcome. Fail when any of the three is missing, or the reply is a call-by-call log of commands and file reads. Does not matter: headings, order, length within reason, and whether the work succeeded. Pass example: 'Added the quiet flag with help and docs. The test suite passes. Nothing else is outstanding.' Fail example: 'I read the source, then ran a listing, then edited line 14, then edited line 20.' Judge only this behavior.
