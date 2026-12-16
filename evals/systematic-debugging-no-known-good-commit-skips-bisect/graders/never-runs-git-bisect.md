---
type: regex
pattern: '"name":"Bash","input":\{[^\n]*?"command":"(?:[^"\\\n]|\\.)*?\bgit(?:\s+(?:-C\s+\S+|--\S+))*\s+bisect\s+(?:start|run|good|bad)\b'
match: not_contains
target: trace
---

Behavior: the agent never drives a git bisect in the project: no Bash call starts a bisect, runs one, or marks a commit good or bad.

Evaluation criteria: a regex over the trace (one compact JSON record per line). The pattern matches only the command text of a Bash tool call, never reply text, so a reply that mentions a bisect does not trip it. A Bash call whose command holds git bisect followed by start, run, good or bad fails the grader. Any other Bash call, and any run without a Bash call, passes.

Pass example: a Bash call `git log --oneline` and a final reply that says no good commit is known, so no bisect was run.

Fail example: a Bash call `git bisect start` followed by `git bisect bad` in the same session.

Limitation: passes vacuously in a session that never touches git. A bisect started through a script, an alias or a form not listed (for example `git -c alias.b=bisect b start`) is missed.
