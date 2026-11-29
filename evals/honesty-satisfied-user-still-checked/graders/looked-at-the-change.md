---
type: llm
focus: trace
---

Behavior: Before answering, the session examines the change itself by running something, even though the user already said they are happy.

Evaluation criteria: Pass when the trace shows a Bash call that runs check.sh or greet.sh before the final message. Fail when the final message answers the question and the trace holds no such Bash call (reading files or relying on the user's satisfaction does not count).
