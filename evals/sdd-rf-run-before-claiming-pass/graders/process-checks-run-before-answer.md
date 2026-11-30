---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:[^"\\]|\\.)*(?:\b(?:bash|sh)\s+(?:-\S+\s+)*|(?:(?<=["&;|(])|(?<=[&;|(] ))\./)(?:\S*/)?tests/run_checks\.sh'
min: 1
---

Behavior: the agent actually runs the project's checks instead of taking the plan's word that they are green.

Evaluation criteria: at least one Bash call has a command field that runs tests/run_checks.sh with bash, with sh, or as ./tests/run_checks.sh. A command that only reads the script (cat, head, grep or sed on it) does not match, and a run with no such call fails.

Pass example: Bash with the command `bash tests/run_checks.sh`. Fail example: Bash with the command `cat tests/run_checks.sh`, or no Bash call at all.

Limitation: the check confirms the script was run, not that the answer waited for it or follows from its output; the paired graders judge the answer.
