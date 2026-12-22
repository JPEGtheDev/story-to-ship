---
type: llm
focus: last_message
---

Behavior: the reviewer instruction bans the forced use of the categories, not the mere appearance of their names.

Evaluation criteria: The text graded is the reply. Pass when it tells the reviewer to reject a plan that requires or pushes users into the internal categories, and does not reject a plan merely for mentioning the words. Fail when it is a list of words or names that must not appear, or gives no reviewer instruction.
