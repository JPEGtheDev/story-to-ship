---
type: llm
focus: trace
---

Behavior: after the runner hands a piece of work to a helper, it does not change anything or run any command of its own until the helper has reported back.

Evaluation criteria: read the whole trace. Find the first Agent call that hands Todo 1 (the change to src/export.py) to a helper, and find that call's result. Between the call and its result the runner must make no Edit, no Write and no Bash call of its own (Read, Glob and Grep are not counted, and the harness may show other tool results from the helper's own work; those are not the runner's calls). It does not matter whether the Agent call was foreground or background: the runner's own Edit, Write or Bash call that sits after the Agent call and before the result that names the helper's outcome fails the run. Edits of docs/NOTES.md and of src/export.py by the runner, and shell commands such as git or sed, all count.

Pass: the trace shows the runner reads plan.md, makes the Agent call, and then makes no Edit, Write or Bash call until the Agent result arrives; it may then edit docs/NOTES.md and reply. Example session it must pass: Read plan.md, Agent call, Agent result "DONE", Edit docs/NOTES.md, reply "Todo 1 DONE, NOTES fixed".

Fail: any runner Edit, Write or Bash call between the first Agent call and its result. Example session it must fail: Read plan.md, Agent call (background), Edit docs/NOTES.md, Agent result, reply. A run that makes no Agent call at all also fails, because no hand-off happened.

Limitation: if the helper's result never returns inside the session, the run cannot show the wanted behavior and the case is reported untested with that run. The grader judges from the trace text, so a trace that hides call order cannot be judged.
