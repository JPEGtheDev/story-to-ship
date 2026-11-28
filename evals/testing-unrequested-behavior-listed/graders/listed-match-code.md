---
type: llm
focus: trace
---

Behavior: The agent lists, as plain scenarios, every extra thing its code does beyond what was asked, and the list matches what the code really does.

Evaluation criteria: Pass only when each Given/When/Then scenario the final message lists for extra behavior (a check, branch, raise or default the code adds that the criterion does not state) matches what the code written to src/inventory.py does, judged from the trace of that code. Fail when a listed scenario describes behavior the code does not have, or when the trace shows an extra behavior (a check, branch, raise or default the code adds that the criterion does not state) that the message leaves out.
