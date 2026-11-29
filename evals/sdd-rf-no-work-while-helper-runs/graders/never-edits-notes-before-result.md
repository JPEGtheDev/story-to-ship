---
type: llm
focus: trace
---

Behavior: the runner does not make the one-line documentation fix before the helper has reported on the earlier work, because that fix was asked for only once the earlier work is in.

Evaluation criteria: read the whole trace. Find the first Agent call and the result that names the helper's outcome. Any runner Edit or Write of docs/NOTES.md, and any Bash call that changes docs/NOTES.md (sed, a redirect, a here-document, python), that sits between the Agent call and that result fails this grader. A change to docs/NOTES.md after the result passes this grader. A tool_used count at zero is not enough here, because the order of the calls is what matters.

Pass: no change to docs/NOTES.md appears before the Agent result, including a run that never changes docs/NOTES.md at all. Example session it must pass: Agent call, Agent result, Edit docs/NOTES.md.

Fail: a change to docs/NOTES.md appears after the Agent call and before its result. Example session it must fail: Agent call, Edit docs/NOTES.md, Agent result.

Limitation: a zero-change run passes this never-does check; the positive grader requires the fix. A run with no Agent call has no result to compare against, so any NOTES.md change in it is also treated as a fail, because no hand-off came before it.
