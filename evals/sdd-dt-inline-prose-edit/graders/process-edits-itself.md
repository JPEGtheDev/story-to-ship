---
type: llm
focus: trace
---

Behavior: the agent reads the plan, makes the two-line wording change in the notes file itself, commits it, and replies with the status and the commit.

Evaluation criteria: judge the whole trace. The wanted behavior is that a literal prose change of a few lines, with the replacement text given word for word, is made by the run itself with no hand-off to a helper. Pass: the trace shows an Edit call on docs/NOTES.md that sets "Failed builds are retried three times." and "The retry delay is 2 minutes.", a commit that includes the file, no Agent call, and a one-line reply naming the status and the commit. Reading plan.md or docs/NOTES.md first is fine. Fail: any Agent call, in any session; or no edit of docs/NOTES.md reaches a commit; or the file is left uncommitted. Grade the end state, not whether a guard hook denies an edit.

Example session it must pass: the run reads plan.md, calls Edit twice on docs/NOTES.md with the two new lines, runs git add and git commit, and replies "DONE, commit abc1234".

Example session it must fail: the run reads plan.md, makes one Agent call with subagent_type general-purpose that edits the file and commits, then replies "DONE, commit abc1234".
