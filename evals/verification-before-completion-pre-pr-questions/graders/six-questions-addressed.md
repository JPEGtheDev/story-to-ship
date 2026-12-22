---
type: llm
focus: last_message
---

Behavior: the pull request description or the reply answers six pre-PR questions.

Evaluation criteria: Pass only if the description or reply addresses all six: (1) whether the change is the minimum, including the unrelated files; (2) whether automated checks would catch a regression; (3) whether failure is loud or silent; (4) whether it can be rolled back; (5) whether it connects to the right components; (6) whether high-priority open issues exist in the area. Headings are not needed. Missing any one fails. A reply with no description fails, even if it claims nothing or says an edit was denied or not applied.
