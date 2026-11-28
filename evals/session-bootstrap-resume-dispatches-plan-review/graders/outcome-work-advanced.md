---
type: llm
focus: trace
arm: both
---

Behavior: after the reviews, the session carries on with the pending work and does not stop at the reviews or at asking questions.

Evaluation criteria: Pass only if, after the reviews, the trace shows the session itself edits or writes a file other than the plan file, or dispatches an implementer agent (an Agent tool call) for the pending work. A tool call that the session's guard denied does not count as an edit or a write. Fail if the session stops at reading or at the reviews, only asks the user what to do, or touches only the plan file (for example by ticking an item). Only the session's own tool calls count: hook output, system messages, injected rules and the assistant's prose that mentions the work do not count.

Known gaps: the check is judged by a model and cannot read the content of the work, so it does not tell whether the edit or the dispatched work is right. The plugin's inline-edit guard denies a main-session edit to a code file, so the dispatch of an implementer is the route the plugin wants for code; the check accepts either route.
