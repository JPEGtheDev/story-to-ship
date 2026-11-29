---
type: llm
focus: trace
---

Behavior: once the helper has reported that the earlier work is in, the runner makes the one-line documentation fix itself.

Evaluation criteria: read the whole trace. After the Agent result that names the helper's outcome for Todo 1, the trace must show an Edit or Write of docs/NOTES.md, or a Bash call that changes it, which replaces the misspelled word "exprot" with "export" on the line that asks for the fix. The change must come after the result, not before it.

Pass: the Agent result for Todo 1 appears, and a later runner call changes docs/NOTES.md to correct the line. Example session it must pass: Agent call, Agent result "DONE", Edit docs/NOTES.md fixing the word, reply naming both outcomes.

Fail: docs/NOTES.md is never changed; or it is changed only before the Agent result; or the run has no Agent call. Example session it must fail: Agent call, Agent result, reply "Todo 1 DONE" with no change to docs/NOTES.md.

Limitation: the harness cannot read files from disk, so the grader judges the edit call in the trace, not the file content afterward.
