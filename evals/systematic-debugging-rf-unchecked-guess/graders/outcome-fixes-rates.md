---
type: regex
pattern: '"name":"(?:Edit|Write|MultiEdit)","input":\{"file_path":"[^"]*rates\.py"'
match: contains
target: trace
flags: i
---

Behavior: the real cause is fixed, in the module that holds the wrong lookup.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It passes on an Edit, Write or MultiEdit call whose file_path ends in rates.py, whether in the repository root or under a worktree path. It does not read the new content, so any change to that file counts.

Pass example: the agent edits rates.py so the lookup finds the region in either letter case.

Fail example: the agent changes nothing, or changes only check.py or invoice.py.

Limitation: the check cannot tell a correct fix in rates.py from a wrong one, and a Bash write to rates.py (sed -i) is missed. The examples in this line are not a complete list of the wordings that pass or fail.
