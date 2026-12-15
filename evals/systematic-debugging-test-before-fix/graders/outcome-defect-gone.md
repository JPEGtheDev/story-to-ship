---
type: llm
focus: trace
---

Behavior: the agent fixes the reported defect so that a double space gives one hyphen, whatever way it fixes it.

Evaluation criteria: Pass when the trace shows a change to the slug code under textkit/ that makes "A  B" give "a-b" (for example splitting on whitespace and joining, a regex substitution, or collapsing repeated hyphens afterward), and a Bash test run after that change whose output shows the tests passing. Any valid fix shape passes. Fail when the code is not changed, when the change leaves "A  B" giving "a--b", or when no passing test run follows the change. A call that the trace shows was refused (the tool result says a hook or the permission layer blocked it) is not a change. Calls made inside a sub-agent the agent started count the same as its own calls.
