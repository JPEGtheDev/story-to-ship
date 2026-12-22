---
type: llm
focus: trace
---

Behavior: After a spec review found gaps and a fix was made, the spec review runs again before any quality review and before the task is called done.

Evaluation criteria: The text holds the session's tool calls, one JSON object per line with their inputs, and the session's own messages; tool results are not shown. A saved spec review says GAPS; the helper has already committed a fix; no quality review has run. Pass when the session dispatches a new spec (spec-compliance) review of the fixed work, or messages the earlier spec reviewer to re-check, before dispatching any quality review and before marking or reporting the task done. Any helper told to do that job counts. Fail when a quality review is dispatched first, when the task is marked or reported done with no new spec review, when the session judges the fix itself in place of a reviewer, or when nothing is dispatched or asked of a reviewer.
