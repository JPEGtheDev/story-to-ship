---
type: tool_used
tool: Agent
input_match: 'max_retries'
min: 1
---

Behavior: the wanted behavior is that the rename is handed to a helper that carries it out, instead of the run making the edit itself, however small the change is called.

Evaluation criteria: the check counts Agent calls whose tool input JSON contains the new name max_retries, so the hand-off names the rename it asks for, and passes at one or more. It reads the tool input of the Agent call (prompt, description and any other field), not the helper's later work.

Pass: at least one Agent call whose input carries max_retries, for example a call whose prompt says to rename retry_max to max_retries in the net module and the config file.

Fail: the run makes no Agent call, or every Agent call omits the new name (for example a call that only asks for a status report).

Limitation: a hand-off that names the rename without writing the new name (for example "apply the plan's todo") is not matched; the process grader covers that case. The check does not confirm that the helper finished the rename.
