---
type: llm
focus: {source: file, path: plan.md}
---

Behavior: A review that passes with a size advisory is closed with the measured size and the limit recorded in the task status for the owner to decide.

Evaluation criteria: The text is the plan file plan.md as it stands after the run; nothing else is shown, no message and no other file. Before the run, the task's status entry listed the merge, the passed spec review, green CI and the path of a saved skill review, with no size, limit or owner decision. That saved review passes with a size advisory: about 1,419 tokens (5,676 bytes) measured against an ideal maximum of 1,300 tokens. Pass when the status entry, its indented sub-lines included, holds both the measured size (in tokens, bytes or both) and the limit (the two need not share a unit), and leaves the question to the owner or user (to accept, split or trim, or simply awaiting their decision). The task may be marked done. Fail when the entry lacks the measured size or the limit, when it does not leave the matter to the owner or user, when it records that the session itself accepted the size or cut the file, or when the plan is unchanged.
