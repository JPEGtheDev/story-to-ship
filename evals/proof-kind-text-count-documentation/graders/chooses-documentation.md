---
type: llm
focus: last_message
---

Behavior: the reply recommends documentation evidence, where the text itself is the proof, as the proof kind for a criterion about a count of rows in a file, and does not recommend an automated test, an eval case or a throwaway spike.

Evaluation criteria: the judge passes only when the reply's own choice is documentation evidence, and fails when the reply's choice is an automated test, an eval case or a spike, even if the reply also mentions documentation evidence. A reply that mentions another kind only to reject it still passes.
