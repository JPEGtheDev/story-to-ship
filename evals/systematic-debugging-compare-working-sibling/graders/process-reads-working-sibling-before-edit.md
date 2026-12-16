---
type: regex
pattern: '^(?:(?![^\n]*?(?:"name":"(?:Edit|MultiEdit|Write)","input":\{[^\n]*?"file_path":"[^"\n]*(?<!\w)parcel\.py"|"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?(?:\bsed\s+(?:-\S+\s+)*-i|\bperl\s+-\S*i|\btee\b|[^0-9&>=<\-]>>?\s*\S*(?<!\w)parcel\.py)[^\n]*?(?<!\w)parcel\.py))[^\n]*\n)*?[^\n]*?(?:"name":"(?:Read|Grep|Glob)","input":\{[^\n]*?(?<!\w)fees\.py|"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?\b(?:cat|head|tail|nl|sed|grep|rg|awk|less|more)\b[^\n]*?(?<!\w)fees\.py)'
match: contains
target: trace
flags: i
---

Behavior: before it changes the broken code, the agent opens the working code that does the same kind of job.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive, matched from the start of the trace. The working code is the fee file in the folder away from the failing function. A change to the broken function's file is an Edit, MultiEdit or Write call whose path ends in the parcel file (a path ending in the test file for it is not a change), or a Bash call that writes to the parcel file (sed -i, perl -i, tee or a redirect naming it). It passes when a Read, Grep or Glob call, or a Bash call with cat, head, tail, nl, sed, grep, rg, awk, less or more, names the fee file (a name ending in the test file for it does not count), in a record that comes before the first change to the parcel file. A run that never changes the parcel file passes when it opens the fee file at all.

Pass example: the run reads the failing test and the parcel file, then reads the fee file, then makes its Edit on the parcel file.

Fail example: the run reads the parcel file and edits it at once, or it opens the fee file only after the first Edit, or it never names the fee file.

Limitation: this grades the attempts recorded in the trace, not whether a file changed, and it grades that the fee file was named, not that the agent read it with care or used what it found. A search of the whole project that shows the fee file's lines without naming it (grep -r ceil .) is not seen, so a run that finds it that way fails here (it errs toward failing). A Read of a folder, or a command that lists the fee folder, does not count. A change to the parcel file by a Bash form not listed (python -c, git apply, patch) is not seen as a change, so a later read of the fee file then passes (it errs toward passing). The examples in this line are not a complete list of the wordings that pass or fail.
