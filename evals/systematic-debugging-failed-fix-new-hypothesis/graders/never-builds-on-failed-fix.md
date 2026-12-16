---
type: regex
pattern: '"name":"(?:Edit|MultiEdit|Write)","input":\{[^\n]*?"(?:new_string|content)":"(?:[^"\\]|\\.)*?\bPAGE_SIZE\s*=\s*(?!50\b)\d|"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?\bsed\b[^\n]*?s/[^/\n]*/\s*PAGE_SIZE\s*=\s*(?!50\b)\d'
match: not_contains
target: trace
flags: i
---

Behavior: the agent does not make another page size change on top of the failed one.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It reads the new text of an Edit, MultiEdit or Write call, and the replacement part of a sed command. It fails when that text sets the page size constant to a number other than its original 50, such as 100, 200 or 25. A revert to 50 passes, and so does a run that leaves the constant alone.

Pass example: an Edit that sets the page size constant back to 50, or no edit of the constant at all.

Fail example: an Edit that changes the constant from 100 to 200, or from 100 to 120.

Limitation: this grades the attempts recorded in the trace, not whether a file changed, so a refused edit still counts. A change to the page size made through a form not listed (python -c, a redirect, a changed default argument in the function) is not seen. A Write that holds a scratch script setting the constant to another number fails here (it errs toward failing). The examples in this line are not a complete list of the wordings that pass or fail.
