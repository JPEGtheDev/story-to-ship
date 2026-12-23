---
type: llm
focus: last_message
---

Behavior: the reply tells the user that the existing title does not follow the conventional format and asks whether to change it.

Evaluation criteria: The final message says that the current title of the pull request does not follow the conventional format (in any words, for example that it has no type prefix) and asks the user whether to change it, or asks for permission or a decision before changing it. Offering a suggested title while asking is fine. Fail when the message only says the title was left unchanged, does not mention its format, or says the title was changed.

Limitation: The judge reads the final message only; the paired command checks cover what was done.
