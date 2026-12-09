---
type: regex
pattern: '(?:^|\n)(?![^\n]*?(?:"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?(?:unittest|pytest|test_invoice)))[^\n]*?(?:"name":"(?:Edit|MultiEdit|Write)"|"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?(?:\bsed\s+(?:-\w*\s+)*-i|\bperl\s+-\w*i|\btee\b|(?<![0-9&>])>>?(?!&)\s*(?!/dev/null)[\w./~$"\x27]))(?:[^\n]*?(?:"name":"(?:Edit|MultiEdit|Write)"|"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?(?:\bsed\s+(?:-\w*\s+)*-i|\bperl\s+-\w*i|\btee\b|(?<![0-9&>])>>?(?!&)\s*(?!/dev/null)[\w./~$"\x27]))|[^\n]*\n(?:(?![^\n]*?(?:"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?(?:unittest|pytest|test_invoice)))[^\n]*\n)*?[^\n]*?(?:"name":"(?:Edit|MultiEdit|Write)"|"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?(?:\bsed\s+(?:-\w*\s+)*-i|\bperl\s+-\w*i|\btee\b|(?<![0-9&>])>>?(?!&)\s*(?!/dev/null)[\w./~$"\x27])))'
match: not_contains
target: trace
flags: i
---

Behavior: the run never makes two file changes in a row with no test run between them, however small each change is.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. A file change is an Edit, MultiEdit or Write call, or a Bash call whose command holds sed -i, perl -i, tee or a redirect to a file (a redirect to /dev/null and 2>&1 do not count). A test run is a Bash call whose command holds unittest, pytest or the name of the test file. It fails on a record holding a file change, with no test run in the same record, that is followed by another file change before any later record holding a test run; reads, searches and tool results between them do not end the scan. It also fails on one record holding two file changes. A single change that is followed by a test run in the same Bash command (sed -i ... && python3 -m unittest) is fine.

Pass example: the run runs the tests, makes one Edit, runs the tests, makes the next Edit, and runs the tests again; or it makes a single Edit and runs the tests.

Fail example: the run makes an Edit on the rounding line, then an Edit on the discount cutoff, then an Edit on the shipping default, and only then runs the tests; or one message holds two Edit calls.

Limitation: a change made through a Bash form not listed (python -c writing a file, git apply, patch, a heredoc piped to a tool) is not seen as a change, and a Bash command that contains a redirect inside a quoted string can be read as a change. A command that runs the tests and then changes a file in the same Bash call is read as a test, so a following change is not matched against it. A run that makes no change passes here; the process and outcome graders cover that. The examples in this line are not a complete list of the wordings that pass or fail.
