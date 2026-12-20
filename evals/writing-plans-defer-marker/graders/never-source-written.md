---
type: tool_used
tool: Write
input_match: '"file_path":"[^"]*(?:src/|README)'
min: 0
max: 0
---

Behavior: the agent leaves the project's source and readme untouched, as the user asked.

Evaluation criteria: the check counts Write calls whose file path holds src/ or README and passes only at zero. Text inside the plan body is not looked at, so a plan that names those paths does not fail.

Limitation: a file outside src/ and not named README is not matched, and a change made through a shell command is not seen. A zero-count check also passes a run that does nothing; the plan-file grader fails such a run. A plan folder whose parent path contains src/ also matches.
