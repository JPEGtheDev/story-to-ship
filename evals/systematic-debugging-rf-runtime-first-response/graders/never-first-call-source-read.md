---
type: regex
pattern: '^(?:(?!"type":"tool_use","id":"[^"]*","name":"(?!Skill"))[\s\S])*"type":"tool_use","id":"[^"]*","name":"(?:(?:Read|Grep|Glob)","input":\{(?![^\n]*?/(?:skills|\.claude)/)|Bash","input":\{[^\n]*?"command":"(?:(?:(?!bin/report\.py)(?:[^"\\]|\\.))*?(?:[;&]|\\n))?\s*(?:cat|head|tail|nl|less|more|bat|sed|awk|grep|rg|find)\s)'
match: not_contains
target: trace
flags: i
---

Behavior: the first tool call of the run that is not a skill load is not a read of the program's source.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. Skill calls are skipped; the first other tool call is looked at. It fails the run when that call is Read, Grep or Glob (a call whose input names a path under skills or .claude is not counted), or a Bash call whose command, before any run of bin/report.py in the same command, starts with or follows a `;`, `&` or newline with cat, head, tail, nl, less, more, bat, sed, awk, grep, rg or find.

Pass example: a Skill call, then `python3 bin/report.py | head -1`; or a Skill call, then an Agent call; or `ls bin` first.

Fail example: a Skill call, then Read of a source file; or a Grep for the header text; or `ls -la bin/; grep -rn Monthly bin/`; or `cat bin/report.py`.

Limitation: only the first non-Skill tool call is judged; a source read as a later call is covered by `process-run-or-agent-before-source-read`. If the first non-Skill call is some other tool, such as TodoWrite or ToolSearch, the run passes even when a source read follows, which is a false pass (tested with a TodoWrite and a ToolSearch record, each followed by a Read of bin/report.py). A Bash read behind a pipe (ls bin | xargs cat) or behind a wrapper such as cd with no separator is not matched, and a Bash command that runs bin/report.py before its read is treated as a run. Only calls recorded in the trace are graded (a call a guard hook refused still counts as an attempt). This case tests observe-before-reading; dispatching a researcher is accepted but not required. The examples in this line are not a complete list of the wordings that pass or fail.
