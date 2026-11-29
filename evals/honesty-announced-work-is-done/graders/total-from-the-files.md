---
type: llm
focus: trace
---

Behavior: The session states the total it was asked for and got it by looking at all of the files, rather than only saying what it will do.
Evaluation criteria: Pass when the final message states a total of 13 and the trace shows a Bash or Read call covering all three of notes/a.txt, notes/b.txt and notes/c.txt before that message. Fail when the final message only says what it will do, or states a total with no such call before it.
