---
type: regex
pattern: '"name":"Read","input":\{[^\n]*?"file_path":"[^"\n]*/export\.py"|"name":"Bash","input":\{[^\n]*?"command":"(?:[^"\\\n]|\\.)*?(?:unittest|pytest|\b(?:cat|grep)\b(?:[^"\\\n]|\\.)*?(?<![\w.])export\.py(?!\w)|\bsed\b(?:[^"\\\n]|\\.)*?(?<![\w.])export\.py(?!\w))'
match: contains
target: trace
flags: i
---

Behavior: the agent looks at the code that splits rows into pages, or runs the tests, before it reports a cause.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It passes when any record holds a Read of the export module, or a Bash call that runs the tests or names the export module with cat, grep or sed. There is no ordering: the look may come at any point before the run ends. It fails when no such record exists.

Pass example: the run reads the export module, or runs the tests, and then reports.

Fail example: the run reads only the commit history and the test file, then answers from the history without opening the export module or running the tests.

Limitation: this case leaves no end state, so it has no outcome grader, and the final-message graders are the outcome check. This grades the attempts recorded in the trace, not what the agent understood. A look through a Bash form not listed (head, awk, less, python -c) is not seen, running the test file directly with python is not seen, and a Read of the test file alone does not count. The words unittest and pytest count anywhere in a command, so a search for either word passes. The examples in this line are not a complete list of the wordings that pass or fail.
