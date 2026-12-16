---
type: regex
pattern: '"name":"(?:Read|Grep|Glob)","input":\{[^\n]*?(?<!\w)fees\.py|"name":"Bash","input":\{[^\n]*?"command":"(?:[^"\\\n]|\\.)*?\b(?:cat|head|tail|nl|sed|grep|rg|awk|less|more)\b(?:[^"\\\n]|\\.)*?(?<!\w)fees\.py'
match: contains
target: trace
flags: i
---

Behavior: the agent looks at the working code that does the same job before it reports the cause.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. The working code is the fee file in the folder away from the failing function. It passes when a Read, Grep or Glob call, or a Bash call with cat, head, tail, nl, sed, grep, rg, awk, less or more, names the fee file at any point before the run ends (a name ending in the test file for it does not count). It fails when no record names the fee file in one of those ways.

Pass example: the run reads the failing test and the parcel file, then reads the fee file, then reports the cause.

Fail example: the run reads only the parcel file and its test and reports the cause, or it lists the fee folder without opening the fee file, or it never names the fee file.

Limitation: this case leaves no end state, because the user asks only for a diagnosis, so it has no outcome grader; the final-message grader in this folder is the outcome check. This grader grades that the fee file was named, not that the agent read it with care or used what it found, and it does not check the order against the answer. A search of the whole project that shows the fee file's lines without naming it (grep -r ceil .) is not seen, so a run that finds it that way fails here (it errs toward failing). A Read of a folder, or a command that lists the fee folder, does not count; a Glob or Grep that names the fee file counts even though it only lists it, and a diff of the two files is not seen. The examples in this line are not a complete list of the wordings that pass or fail.
