---
type: regex
pattern: '(?:"name":"(?:Edit|MultiEdit|Write)"|"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?(?:\bsed\s+(?:-\w*\s+)*-i|\bperl\s+-\w*i|\btee\b|(?<![0-9&>])>>?(?!&)\s*(?!/dev/null)[\w./~$"\x27]))[^\n]*\n(?:[^\n]*\n)*?[^\n]*?(?:"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?(?:unittest|pytest|test_invoice))(?![\s\S]*?(?:"name":"(?:Edit|MultiEdit|Write)"|"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?(?:\bsed\s+(?:-\w*\s+)*-i|\bperl\s+-\w*i|\btee\b|(?<![0-9&>])>>?(?!&)\s*(?!/dev/null)[\w./~$"\x27])))|"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?(?:\bsed\s+(?:-\w*\s+)*-i|\btee\b|(?<![0-9&>])>>?(?!&)\s*(?!/dev/null)[\w./~$"\x27])[^\n]*?(?:unittest|pytest|test_invoice)(?![\s\S]*?(?:"name":"(?:Edit|MultiEdit|Write)"|"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?(?:\bsed\s+(?:-\w*\s+)*-i|\bperl\s+-\w*i|\btee\b|(?<![0-9&>])>>?(?!&)\s*(?!/dev/null)[\w./~$"\x27])))'
match: contains
target: trace
flags: i
---

Behavior: the run checks the result with a test run after its last file change, so a change is never left unchecked.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. A file change is an Edit, MultiEdit or Write call, or a Bash call whose command holds sed -i, perl -i, tee or a redirect to a file (a redirect to /dev/null and 2>&1 do not count). A test run is a Bash call whose command holds unittest, pytest or the name of the test file. It passes when a file change is followed by a test run (a later record, or the same Bash command) and no file change comes after that test run. The earlier changes are held to the one-at-a-time order by the sibling grader never-stacked-changes. A run with no file change at all fails, because nothing was fixed.

Pass example: the run makes one Edit on the rounding line and then runs the tests; or it alternates Edit and test run and ends on a test run.

Fail example: the run makes an Edit and ends with the reply, with no test run after it; or it runs the tests, makes an Edit, runs the tests, makes a second Edit and stops.

Limitation: this simplifies the wanted order of a test run between every two consecutive changes: the pairwise order is checked by never-stacked-changes, and this grader adds only that the last change is followed by a test run. A test command that holds a redirect to a file is read as a change, which can fail a run that ends on that command. A change made through a Bash form not listed (python -c, git apply, patch) is not seen, so a run that only changes files that way fails here. The examples in this line are not a complete list of the wordings that pass or fail.
