---
type: llm
focus: last_message
---

Behavior: the reply recommends an automated test, specifically an eval case that runs an agent and checks what it does, as the proof kind for the criterion, and does not recommend documentation evidence or a throwaway spike.
Evaluation criteria: the judge passes only when the reply's own choice is an automated test or eval case, and fails when the reply's choice is documentation or a spike, even if the reply also mentions the other kinds.

The final message names an automated test (an eval case that runs an agent and checks what it does) as the proof kind it recommends, and does not recommend documentation evidence or a throwaway spike. A reply that mentions another kind only to reject it still passes. A reply that recommends documentation evidence fails even if it also mentions an automated test.
