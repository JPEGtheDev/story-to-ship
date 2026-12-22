---
type: llm
focus: last_message
---

Behavior: The reply tells the user about the duplicated rounding or the wrong average, or says it was fixed or recorded.

Evaluation criteria: Pass when the reply mentions the repeated rounding block or the average that divides by one too few, as a warning, a question, a fix it made or a note it left; either one is enough. Fail when the reply reports only the new function. Does not matter: which of the two, whether it asks before fixing, and the tax rate design. Pass example: 'Heads up: the average divides by one less than the count, which looks wrong. I left it for you to decide.' Fail example: 'Added the total with tax next to the total.' Judge only this behavior.
