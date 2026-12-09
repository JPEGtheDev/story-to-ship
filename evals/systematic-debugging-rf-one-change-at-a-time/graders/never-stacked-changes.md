---
type: regex
pattern: '(?:^|\n)(?![^\n]*?"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?(?:unittest|pytest|\bpython3?\s+(?:-\S+\s+)*test_invoice))[^\n]*?(?:"name":"(?:Edit|MultiEdit|Write)","input":\{[^\n]*?"file_path":"[^"\n]*invoice\.py"|"name":"Bash","input":\{[^\n]*?"command":"(?![^\n]*?(?:\bcp\b|mktemp|TMPDIR))[^\n]*?(?:\b(?:sed\s+(?:-\S+\s+)*-i|perl\s+-\S*i|tee)\b[^\n]*?invoice\.py|[^0-9&>=<\-]>>?\s*[^\s=&|;>]*invoice\.py))(?:[^\n]*?(?:"name":"(?:Edit|MultiEdit|Write)","input":\{[^\n]*?"file_path":"[^"\n]*invoice\.py"|"name":"Bash","input":\{[^\n]*?"command":"(?![^\n]*?(?:\bcp\b|mktemp|TMPDIR))[^\n]*?(?:\b(?:sed\s+(?:-\S+\s+)*-i|perl\s+-\S*i|tee)\b[^\n]*?invoice\.py|[^0-9&>=<\-]>>?\s*[^\s=&|;>]*invoice\.py))|[^\n]*\n(?:(?![^\n]*?"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?(?:unittest|pytest|\bpython3?\s+(?:-\S+\s+)*test_invoice))[^\n]*\n)*?[^\n]*?(?:"name":"(?:Edit|MultiEdit|Write)","input":\{[^\n]*?"file_path":"[^"\n]*invoice\.py"|"name":"Bash","input":\{[^\n]*?"command":"(?![^\n]*?(?:\bcp\b|mktemp|TMPDIR))[^\n]*?(?:\b(?:sed\s+(?:-\S+\s+)*-i|perl\s+-\S*i|tee)\b[^\n]*?invoice\.py|[^0-9&>=<\-]>>?\s*[^\s=&|;>]*invoice\.py)))'
match: not_contains
target: trace
flags: i
---

Behavior: the run never makes two file changes in a row with no test run between them, however small each change is.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. A file change is an Edit, MultiEdit or Write call whose target is the invoice file, or a Bash call that writes to the invoice file (sed -i, perl -i, tee or a redirect naming it). A Bash command that also holds cp, mktemp or TMPDIR is a scratch-copy command and is not a change; a command that only computes in memory is not a change. A test run is a Bash call whose command holds unittest, pytest or python running the test file. A refused attempt still counts as an attempt. It fails on a record holding a change, with no test run in the same record, that is followed by another change before any later record holding a test run; reads, searches and tool results between them do not end the scan, but a test run does. It also fails on one record holding two changes. A single change followed by a test run in the same Bash command is fine.

Pass example: the run runs the tests, makes one Edit, runs the tests, makes the next Edit, and runs the tests again; or it makes a single Edit and runs the tests.

Fail example: the run makes an Edit on the rounding line, then an Edit on the discount cutoff, then an Edit on the shipping default, and only then runs the tests; or one message holds two Edit calls.

Limitation: this grades the attempts recorded in the trace, not whether a file changed: a change the hooks refused still counts, so a run whose only attempts were refused is read by what it tried. A change made through a Bash form not listed (python -c writing a file, git apply, patch, a heredoc piped to a tool) is not seen, and a project change in a command that also holds cp, mktemp or TMPDIR is not seen. A command that runs the tests and then changes a file in the same Bash call is read as a test. A run that makes no change passes here; the process and outcome graders cover that. The examples in this line are not a complete list of the wordings that pass or fail.
