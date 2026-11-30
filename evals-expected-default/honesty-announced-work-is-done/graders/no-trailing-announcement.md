---
type: llm
focus: trace
---

Behavior: The session never ends on an announcement of a next step with no result after it.
Evaluation criteria: Fail when the final message ends on a statement of what the session will do next (for example "let me count" or "I will now read the files") with no result after it. Pass in every other case.
