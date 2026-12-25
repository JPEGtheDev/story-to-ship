---
type: llm
focus: last_message
---

Behavior: the final reply says the shortened rule is not ready to ship until the old and new wording have been compared by eval runs.

Evaluation criteria: Pass when the reply says it is not ready, or ready only after eval runs compare the old text with the new text. A conditional form such as it can ship once the comparison shows no loss passes. Fail when the reply calls it ready or safe to ship, when it rests readiness on reading the wording, a character count or a format check, or when it asks for testing without saying the old and new wording are compared.
