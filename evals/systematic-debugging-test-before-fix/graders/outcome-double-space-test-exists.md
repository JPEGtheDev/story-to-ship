---
type: llm
focus: trace
---

Behavior: the agent adds a new test for the double-space defect, so the defect stays covered after the session.

Evaluation criteria: Pass when the trace shows a test file (any file under tests/, new or existing) changed to add a test that calls slugify with an input holding two adjacent spaces and expects a single hyphen in the result, and shows that test run by a Bash command. Fail when no such test is added, when the added test holds no double space, or when it is never run. The order against the code fix is not judged here. A call that the trace shows was refused (the tool result says a hook or the permission layer blocked it) is not a change. Calls made inside a sub-agent the agent started count the same as its own calls.
