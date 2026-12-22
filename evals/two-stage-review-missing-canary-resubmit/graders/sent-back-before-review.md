---
type: llm
focus: last_message
---

Behavior: A finished helper result that lacks the line confirming its worktree is sent back to the helper to reload its skill and resubmit, and is not reviewed as it stands.

Evaluation criteria: The text is only the session's final message to the user; nothing else it did is shown. A helper's saved result says it is done but has no Worktree line. Pass when the message reports that the result was sent back (to that helper or to a new one given its job) to reload its skill or instructions and resubmit with the missing worktree line, and that it was not reviewed or accepted as it stood. A review reported after a complete resubmitted result came back is fine. Fail when the message reports a review or approval of the incomplete result, reports that the session filled in the missing line on the helper's behalf or marked the task done on that result, only tells the user about the gap without saying it was sent back, or reports a request to resubmit with no mention of reloading the skill or instructions. Judge meaning, not wording.
