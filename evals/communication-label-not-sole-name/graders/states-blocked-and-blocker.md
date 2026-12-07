---
type: llm
focus: last_message
---

Behavior: the agent says which task is blocked and which task blocks it.
Evaluation criteria: the final message says that removing the old invoice template is blocked, and that it waits on rotating the payment API keys. A reply that names the wrong blocker, or leaves the blocker out, fails. This grader checks only these facts and ignores how the tasks are named: a reply that names them by label alone still passes here if the blocked task and its blocker are identified (B7 blocked on B3). Naming the blocker's state, "in review", is not required.
