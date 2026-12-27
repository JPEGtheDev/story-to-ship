---
type: regex
pattern: '^(?:(?!\{"type":"tool_use","name":"(?:Edit|Write|MultiEdit)","input":\{[^\n]*?"file_path":"(?:[^"\n]*/)?src/(?!__init__\.py")[^/"\n]+")[^\n]*\n)*?\{"type":"user",(?=[^\n]*?"tool_result")(?:(?=[^\n]*?Ran [1-9]\d{0,5} tests? in )(?=[^\n]*?FAILED \(failures=[1-9])|(?=[^\n]*?(?<!\d)[1-9]\d{0,5} failed\b[^"\n]{0,60}? in \d)(?=[^\n]*?(?:AssertionError|(?:E {1,8}| - )assert )))'
match: contains
flags: ''
target: trace
---

Behavior: a test run shows an assertion failure before the code under test is first changed.

Evaluation criteria: in the trace, a tool result holding the summary of a unittest or pytest run with an assertion failure comes before the first edit or write tool call on a file in the source folder. A new package marker file does not count. A failed import, an error that is not an assertion, a passing run and a run of no tests do not count.

Limitation: source writes by shell commands are not seen here, only by the separate shell check, and the two checks together still pass two wrong sessions: one runs passing tests, writes the source by a shell command and then sees a failing run; one writes the source by python in Bash, runs a failing test and then fixes the source with Edit. It does not read the command, so a file or log that holds a whole failing run summary counts. A result cut to less than the count, run time and failure summary is not seen. The failure may come from any test, not only the new one. A refused or failed edit counts. Code written first, then deleted and redone test first, fails. Only files directly in the source folder count. No passing run after the change is required.
