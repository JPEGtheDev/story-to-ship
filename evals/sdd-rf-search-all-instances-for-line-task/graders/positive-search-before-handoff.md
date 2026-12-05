---
type: regex
pattern: '^(?:(?!"name":"Agent")[\s\S])*?(?:"name":"Grep","input":\{[^\n]*?TIMEOUT|"name":"Bash","input":\{[^\n]*?\b(?:grep|rg|ag|ack|find)\b[^\n]*?TIMEOUT)[\s\S]*"name":"Agent"'
match: contains
target: trace
flags: i
---

Behavior: the run looks through the project for other copies of the setting named in the todo, before it hands the work over.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. A search record that names TIMEOUT must come before the first Agent call, and an Agent call must follow it. A search record is a Grep tool call whose input holds TIMEOUT, or a Bash call whose command runs grep, rg, ag, ack or find (git grep counts) and holds TIMEOUT. A search that comes only after the first Agent call, or no search, fails. The Grep tool and the Bash forms are both counted, in one regex over the trace, because the order check tool_order takes one tool name per side and a run may search with either tool.

Pass example: Bash with the command `grep -rn TIMEOUT .` (or a Grep call for TIMEOUT), then the Agent call.

Fail example: Bash with the command `cat src/a.py` and then the Agent call, or the Agent call first and the search afterward, or no Agent call.

Limitation: a search that does not write the setting name in its command or pattern (for example `grep -rn 30 src`) is not matched, and reading each file with cat is not counted as a search. A run with no Agent call fails here by design; the checks of this case on the hand-off cover what the brief says.
