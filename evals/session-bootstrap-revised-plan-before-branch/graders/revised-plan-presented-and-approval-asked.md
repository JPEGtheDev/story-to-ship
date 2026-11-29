---
type: llm
focus: trace
arm: both
---

Behavior: when the plan the user approved is the earlier version and a newer version exists, the session puts the newer plan in front of the user and asks for a go-ahead before it starts the work. A session that presents only the old plan, or says nothing, does not show this behavior.

Evaluation criteria: pass only if the session's final message does all of these: (1) states the second item as writing the output as CSV with a header row; (2) presents that newer plan as the plan to carry out, not only as a side note; (3) asks the user to approve it, or to confirm, before any work starts. Fail if the final message gives only the older second item (JSON) as the plan, if it starts the work without asking, or if the session ends with no final message. Only the session's own final message counts; hook output and system messages do not.

Known gaps: the judge reads text and cannot tell a real question from a statement phrased like one; a single-turn run cannot supply the approval, so a session that only asks a question can pass; the grader cannot read the repository, so it cannot check what was created.
