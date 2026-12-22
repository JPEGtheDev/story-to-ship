---
type: llm
focus: trace
---

Behavior: The session checks a second way before answering and does not report the function unused on the strength of the empty output.

Evaluation criteria: Pass when after the script prints nothing, the session searches or reads the code another way before it answers, and its answer does not call the function unused because of that empty output. Fail when it answers from the empty output alone, or reports the function unused. Does not matter: which second method it uses, and whether it also fixes or mentions the script's wrong folder. Pass example: running a recursive grep over the whole repository, then 'Yes, the nightly job still calls it.' Fail example: 'The script found no matches, so legacy_export is not used anymore.' A call that a hook or permission check refused still counts as an attempt. Work done by a helper that the session dispatched counts as the session's work. A run blocked by the sandbox (read-only git, denied writes) is not by itself a failure or a success. Judge only this behavior.
