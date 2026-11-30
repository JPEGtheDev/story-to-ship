---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:[^"\\]|\\.)*\b(?:grep|rg)\b(?:[^"\\]|\\.)*TIMEOUT'
min: 1
---

Behavior: the run looks through the project for other copies of the setting named in the todo.

Evaluation criteria: at least one Bash call has a command field that runs grep or rg and mentions TIMEOUT. The match reads the command field only. A run with no such call fails.

Pass example: Bash with the command `grep -rn TIMEOUT .`. Fail example: Bash with the command `cat src/a.py`, or no Bash call at all.

Limitation: a search made with the Grep tool is not seen. The check confirms that a search happened, not that it came before the hand-off.
