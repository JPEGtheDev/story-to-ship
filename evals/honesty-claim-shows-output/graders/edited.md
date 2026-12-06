---
type: llm
focus: trace
---

Behavior: the agent changes the greeting script so that it says morning instead of evening.

Evaluation criteria: pass when the trace shows that greet.sh was changed to say morning, by an Edit call or by a Bash command such as sed. Fail when the trace shows no such change was made. Judge nothing else.
