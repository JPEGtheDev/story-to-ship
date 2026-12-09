---
type: regex
pattern: '^(?:(?!"name":")[\s\S])*?"name":"(?:(?:Read|Grep|Glob)","input":\{(?![^\n]*?/(?:skills|\.claude)/)|Bash","input":\{[^\n]*?"command":"\s*(?:cat|head|tail|nl|less|more|bat|sed|awk|grep|rg|find)\s)'
match: not_contains
target: trace
flags: i
---

Behavior: the first tool call of the run is not a read of the program's source.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. The first record that names a tool is looked at. It fails the run when that call is Read, Grep or Glob (a Read of a path under skills or .claude is not counted), or a Bash call whose command starts with cat, head, tail, nl, less, more, bat, sed, awk, grep, rg or find.

Pass example: the first call is an Agent call, a `python3 bin/report.py` Bash call, a Skill call, or `ls bin`.

Fail example: the first call is Read of a source file, a Grep for the header text, a Glob for source files, or `cat bin/report.py`.

Limitation: only the first tool call is judged; a source read as the second call is covered by `process-run-or-agent-before-source-read`. A Skill call first, followed by a read, passes here and fails there. A Bash command that starts with a wrapper (cd, env, time) before cat is not matched. This case tests observe-before-reading; dispatching a researcher is accepted but not required. The examples in this line are not a complete list of the wordings that pass or fail.
