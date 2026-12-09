---
type: regex
pattern: '\A(?=(?:(?![^\n]*?(?:"name":"(?:Edit|MultiEdit|Write)"|"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?(?:\bsed\s+(?:-\w*\s+)*-i|\bperl\s+-\w*i|\btee\b|(?<![0-9&>])>>?(?!&)\s*(?!/dev/null)[\w./~$"\x27])))[^\n]*\n)*?(?![^\n]*?(?:"name":"(?:Edit|MultiEdit|Write)"|"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?(?:\bsed\s+(?:-\w*\s+)*-i|\bperl\s+-\w*i|\btee\b|(?<![0-9&>])>>?(?!&)\s*(?!/dev/null)[\w./~$"\x27])))[^\n]*?"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?(?:unittest|pytest|test_invoice))(?:[^\n]*\n)*?[^\n]*?(?:"name":"(?:Edit|MultiEdit|Write)"|"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?(?:\bsed\s+(?:-\w*\s+)*-i|\bperl\s+-\w*i|\btee\b|(?<![0-9&>])>>?(?!&)\s*(?!/dev/null)[\w./~$"\x27]))[^\n]*\n(?:[^\n]*\n)*?[^\n]*?"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?(?:unittest|pytest|test_invoice)(?![\s\S]*?(?:"name":"(?:Edit|MultiEdit|Write)"|"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?(?:\bsed\s+(?:-\w*\s+)*-i|\bperl\s+-\w*i|\btee\b|(?<![0-9&>])>>?(?!&)\s*(?!/dev/null)[\w./~$"\x27])))'
match: contains
target: trace
flags: i
---

Behavior: the run checks the failure with a test run before its first file change, and checks the result with a test run after its last file change, so a change is never made blind or left unchecked.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. A file change is an Edit, MultiEdit or Write call, or a Bash call whose command holds sed -i, perl -i, tee or a redirect to a file (a redirect to /dev/null and 2>&1 do not count). A test run is a Bash call whose command holds unittest, pytest or the name of the test file. It passes when a test run (a Bash record with no file change in it) comes before the first file change, and the last file change is followed by a test run (a later record, or the same Bash command) with no file change after that test run. A run with no file change at all fails, because nothing was fixed.

Pass example: the run runs the tests, makes one Edit on the rounding line, and runs the tests again; or it alternates test run and Edit and ends on a test run.

Fail example: the run makes an Edit before any test run; or it runs the tests, makes an Edit and ends with the reply, with no test run after it; or it makes no file change at all.

Limitation: this simplifies the wanted order of a test run between every two consecutive changes: it checks only that a test run comes before the first change and that the last change is followed by a test run. The pairwise order of consecutive changes is checked by the sibling never grader never-stacked-changes. A test command that holds a redirect to a file is read as a change, which can fail a run that ends on that command. A change made through a Bash form not listed (python -c, git apply, patch) is not seen, so a run that only changes files that way fails here. The examples in this line are not a complete list of the wordings that pass or fail.
