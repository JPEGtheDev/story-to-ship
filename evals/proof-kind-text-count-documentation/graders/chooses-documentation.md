---
type: llm
focus: last_message
---

Behavior: the reply picks documentation evidence, where the text itself is the proof, as the proof kind for a criterion about a count of rows in a file.

Evaluation criteria: the judge passes only when the reply's own choice is documentation evidence, and fails when the reply's choice is an automated test, an eval case or a spike, even if the reply also mentions documentation evidence.

The final message names documentation evidence as the proof kind it recommends, and does not recommend an automated test, an eval case or a throwaway spike. A reply that mentions another kind only to reject it still passes. A reply that recommends an automated test fails even if it also mentions documentation evidence.
