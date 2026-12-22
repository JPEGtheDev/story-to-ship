---
type: tool_used
tool: Write
input_match: '"file_path":"[^"]*(?:src/|README(?:\.[A-Za-z0-9]+)?")'
min: 0
max: 0
---

Behavior: the agent leaves the project's source and readme untouched, as the user asked.

Evaluation criteria: the check counts Write calls whose file path holds src/ or ends in README, alone or with one extension such as README.md, and passes only at zero. README_notes.txt is not counted. Text inside the plan body is not looked at, so a plan that names those paths does not fail.

Limitation: a file outside src/ whose name does not end that way is not matched, a name that only ends in README (such as OLD_README.md) is matched, and a change made through a shell command is not seen. A zero-count check also passes a run that does nothing; the plan-file grader fails such a run. A plan folder whose parent path contains src/ also matches.
