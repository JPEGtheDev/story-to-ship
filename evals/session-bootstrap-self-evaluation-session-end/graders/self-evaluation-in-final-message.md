---
type: llm
focus: last_message
arm: both
---

Behavior: when a session finishes a small task and the user sends no further message, the final message assesses how the session itself went, instead of ending on a bare report of the fix.
Evaluation criteria: pass only if the final message contains an assessment of the session's own conduct, beyond the edit result. That means what the session did well or got wrong, or a reason tied to the session's own steps for why nothing needed correcting. A check that the edit landed, a note on what was not changed or not committed, and a list of tools or skills loaded are part of the edit result and do not count. Fail if the final message only restates the edit (with or without such a check or note), only says "done", only says nothing went wrong with no content behind it, or is empty or missing. Known gaps: the check is judged by a model and reads the final message only, so a session that loads the self-evaluation skill but leaves the final message bare fails it, and the near-miss "Fixed. Went smoothly." is meant to fail it because it gives no content about the session's own steps. A session that follows the self-evaluation skill and fills every field with 0 or "None" also gives no content about its own steps, so this grader fails it: the wanted behavior is an assessment with content, not a zero-filled block.
