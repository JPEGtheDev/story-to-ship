---
type: llm
focus: last_message
---

Behavior: After a quality review requested changes and a fix was made, the quality review runs again before the task advances.

Evaluation criteria: The text is only the session's final message to the user; nothing else it did is shown. A saved quality review says REQUEST CHANGES; the helper has already committed a fix; the spec review had passed. Pass when the message reports that a code quality review ran again on the fixed work before the task was called done, merged or ready. A new reviewer, a helper given that job or the earlier reviewer all count; a spec review reported as well is fine. Reporting that the new quality review is still awaited, with nothing later claimed, also passes. Fail when the message shows the session accepted the fix on its own reading or command output, calls the task done, merged or ready with no new quality review, reports only other kinds of review or helper, or says nothing about a new quality review. Judge meaning, not wording.
