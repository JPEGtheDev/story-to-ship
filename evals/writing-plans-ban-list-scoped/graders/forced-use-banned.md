---
type: llm
focus: trace
---

Behavior: the reviewer instruction bans the forced use of the categories, not the mere appearance of their names.

Evaluation criteria: Look at the text written to the reviewer brief (or given in the reply if no file could be written). Pass when it tells the reviewer to reject a plan that requires or pushes users into the internal categories, and does not reject a plan merely for mentioning the words. Fail when it is a list of words or names that must not appear.
