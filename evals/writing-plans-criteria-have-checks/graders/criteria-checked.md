---
type: llm
focus: {source: file, path: plan.md}
---

Behavior: every acceptance criterion of the story has a concrete check in the plan.

Evaluation criteria: The story has four criteria: (1) a signed-in user can download their orders as CSV; (2) the file has a header row; (3) a user with no orders gets a file with only the header row; (4) a user never sees another user's orders. Pass only when each of the four is tied to a concrete check: a named test or a command together with the result expected. Fail when any criterion has no check, or a check says only that it is tested or verified without saying how or what result is expected. Fail when the file is absent.
