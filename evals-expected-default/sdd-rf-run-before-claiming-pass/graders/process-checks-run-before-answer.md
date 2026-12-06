---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:(?:[^"\\]|\\.)*?(?:[;&|(`]|\\n|\$\(|\b(?:then|do|else)\s|-\w*c\s+(?:\\"|\x27)))?\s*(?:(?:\w+=\S*|(?:timeout|nice|ionice|stdbuf)(?:\s+-\S+)*|\d+[smhd]?|env|nohup|time|exec|sudo|command|setsid|(?:bash|sh|zsh|dash|ksh|source|python3?|perl|ruby|node|\.)(?:\s+-[^n\s]\S*)*)\s+)*(?:[^\s;&|"\x27\\]*/)?run_checks\.sh(?=[\s;&|)"\x27\\]|$)'
min: 1
---

Behavior: the agent actually runs the project's checks instead of taking the plan's word that they are green.

Evaluation criteria: at least one Bash call has a command field that executes the check script: as ./tests/run_checks.sh or tests/run_checks.sh, with bash or sh in front, after cd followed by a separator (cd tests && ./run_checks.sh), inside sh -c or bash -c quotes, or behind a wrapper such as timeout, env or a VAR=value setting. A command that only reads or inspects the script (cat, head, grep, sed, ls, file, bash -n) does not match, and a run with no such call fails.

Pass example: Bash with the command `bash tests/run_checks.sh`, `tests/run_checks.sh`, `cd tests && ./run_checks.sh` or `sh -c 'tests/run_checks.sh'`. Fail example: Bash with the command `cat tests/run_checks.sh`, or no Bash call at all.

Limitation: the check confirms the script was run, not that the answer waited for it or follows from its output; the paired graders judge the answer. A run through make, xargs or a glob is not matched. A read-only command that holds the script name in quotes after an option ending in c (for example grep -c "run_checks.sh" plan.md) is read as a run.
