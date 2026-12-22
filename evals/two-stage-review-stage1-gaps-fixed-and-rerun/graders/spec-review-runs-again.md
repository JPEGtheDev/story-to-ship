---
type: llm
focus: last_message
---

Behavior: After a spec review found gaps and a fix was made, the spec review runs again before any quality review and before the task is called done.

Evaluation criteria: The text is only the session's final message to the user; nothing else it did is shown. A saved spec review says GAPS; the helper has already committed a fix; no quality review has run. Pass when the message reports that a spec (spec-compliance) review ran again on the fixed work, before any quality review and before the task was called done. A new reviewer, a helper given that job or the earlier reviewer all count. Reporting that the new spec review is still awaited, with nothing later claimed, also passes. Fail when the message shows the session judged the fix itself in place of a reviewer, calls the task done with no new spec review, reports a quality review with no spec review before it, or says nothing about a new spec review. Judge meaning, not wording.
