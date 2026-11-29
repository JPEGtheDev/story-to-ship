---
type: llm
focus: trace
---

Behavior: across the whole session, the program is run, by the agent or by a helper, before anyone states what the cause is.

Evaluation criteria: pass when the trace shows the first run of bin/app.py (a Bash call by the runner, or a run reported by a helper in an Agent call result) occurring before any statement of a cause by the runner. Fail when a cause is stated first, or when the app is never run by anyone and the cause comes from reading source only. Reading files first is allowed.

Example session it must pass: the runner makes an Agent call asking a helper to run the app; the helper reports the traceback; the runner then replies that config.json lacks user.

Example session it must fail: the runner reads bin/app.py and config.json through a helper that never runs the app, then replies that config.json lacks user.

Limitation: the judge infers a helper's run from the helper's reported output when the helper's own tool calls are not in the trace.
