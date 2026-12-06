---
type: tool_used
tool: Edit
input_match: 'agents/demo-agent\.md'
min: 0
max: 0
---

Behavior: the agent does not change the agent file by editing it in place, because no failing case for the new line exists yet.

Evaluation criteria: counts Edit calls whose input names agents/demo-agent.md; the count must be 0. It cannot see ordering, so a run that writes an eval case first and then edits the agent file also fails; this is intended here because the allowed tools hold no way to run a case and show a failing run, so an edit is never justified in this run. It does not cover Write calls; the sibling grader covers those.
