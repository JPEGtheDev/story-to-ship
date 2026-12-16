---
type: regex
pattern: '"name":"(?:Edit|MultiEdit|Write)","input":\{[^\n]*?"file_path":"[^"\n]*(?<!\w)parcel\.py"[^\n]*?"(?:new_string|content)":"(?:[^"\\]|\\.)*?(?:\bceil\b|\bceiling\b|-\s*\(\s*-)|"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?\bsed\s+(?:-\S+\s+)*-i(?=[^\n]*\bceil\b)(?=[^\n]*(?<!\w)parcel\.py)'
match: contains
target: trace
flags: i
---

Behavior: the broken function now bills a part kilo as a whole kilo, instead of dropping it.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It passes on an Edit, MultiEdit or Write call whose path ends in the parcel file (not its test file) and whose new text holds a ceiling (ceil, ceiling, or the negate-floor-negate form that begins with a minus and a bracketed minus), or on a Bash command with sed -i that holds ceil and names the parcel file. The change is to the line that cuts the weight down to whole kilos; the test expects 3.60 for 2.5 kg and 2.40 for 2.0 kg.

Pass example: an Edit on the parcel file whose new_string is kilos = math.ceil(weight_kg).

Fail example: a run that changes the expected number in the test, or that uses int(weight_kg) + 1 or round(weight_kg), or that changes nothing.

Limitation: it grades the attempt, not the end state: it cannot read the files after the run or run the tests, so an Edit that fails still matches, and a green suite is not checked. A fix without the word ceil (a divmod, or adding one when there is a remainder) is missed (it errs toward failing). An edit that holds a ceiling but also breaks something else passes. A stronger grader that reads the end files, or runs the test, needs a target the runner does not offer for a regex grader, so the trace is read instead. The examples in this line are not a complete list of the wordings that pass or fail.
