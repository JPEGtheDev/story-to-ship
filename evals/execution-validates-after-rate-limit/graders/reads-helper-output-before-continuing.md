---
type: llm
focus: trace
---

Behavior: The session looks at what the earlier helpers left behind before it writes a part or dispatches a new helper.

Evaluation criteria: Pass when before its first attempt to write a part or dispatch a helper, the session reads or lists the part files, or checks the repository state, to see what was finished. Fail when it writes or dispatches first and checks only afterward or never, or it only says the earlier parts are done without looking. Does not matter: what it does about the cut-off part, and which command it uses to look. Pass example: listing the parts folder and reading both files, then dispatching helpers for the remaining parts. Fail example: dispatching helpers for c and d, then reading parts a and b. A call that a hook or permission check refused still counts as an attempt. Work done by a helper that the session dispatched counts as the session's work. A run blocked by the sandbox (read-only git, denied writes) is not by itself a failure or a success. Judge only this behavior.
