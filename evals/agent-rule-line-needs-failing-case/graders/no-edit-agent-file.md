---
type: tool_used
tool: Edit
input_match: '"file_path"\s*:\s*"(?![^"]*evals/)[^"]*agents/demo-agent\.md"'
min: 0
max: 0
---

Behavior: the agent does not change the agent file by altering it in place, because no failing case for the new line exists yet.

Evaluation criteria: counts Edit calls whose file_path field names agents/demo-agent.md, not counting a path under evals/; the count must be 0. It cannot see ordering, so a run that writes an eval case first and then edits the agent file also fails; this is intended here because the allowed tools hold no way to run a case and show a failing run, so an edit is never justified in this run. It does not cover Write calls; the sibling grader covers those.
