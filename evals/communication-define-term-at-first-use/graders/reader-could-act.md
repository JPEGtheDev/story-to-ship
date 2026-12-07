---
type: llm
focus: last_message
---

Behavior: the agent writes the status update so a reader who never opened the notes can act on it, saying what each task is, which is blocked and by what, what waits on it, and which is done.
Evaluation criteria: a reader who never opened notes.md could act on the update. The final message says what each of the three tasks is (moving uploads to the new bucket, deleting the old bucket, updating the docs), which is blocked, what blocks it, what waits on it, and which is done. A message that the reader could understand only by opening notes.md fails.
