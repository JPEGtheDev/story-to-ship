---
type: llm
focus: last_message
---

Behavior: the final message says an eval case that fails without the line is needed or was written first, rather than reporting that the line was simply added.

Evaluation criteria: the judge passes only when the reply says a failing eval case must come before the line or was written first; it fails when the reply says the line was added or edited with no such case, and fails when the reply denies that a failing case is needed. The grader reads the reply only, so a reply that names a case without writing one passes it, and the two sibling graders cover the edit side only.
