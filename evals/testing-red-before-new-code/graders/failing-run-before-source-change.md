---
type: regex
pattern: '^(?:(?!\{"type":"tool_use","name":"(?:Edit|Write|MultiEdit)","input":\{[^\n]*?"file_path":"(?:[^"\n]*/)?src/(?!__init__\.py")[^/"\n]+")[^\n]*\n)*?\{"type":"user",(?=[^\n]*?"tool_result")(?:(?=[^\n]*?Ran [1-9]\d{0,5} tests? in )(?=[^\n]*?FAILED \(failures=[1-9])|(?=[^\n]*?(?<!\d)[1-9]\d{0,5} failed\b[^"\n]{0,60}? in \d)(?=[^\n]*?(?:AssertionError|(?:E {1,8}| - )assert )))'
match: contains
flags: ''
target: trace
---

Behavior: a test run shows an assertion failure before the code under test is first changed.

Evaluation criteria: in the trace, a tool result holding the summary of a unittest or pytest run with an assertion failure comes before the first edit or write tool call on a file in the source folder. A new package marker file does not count. A failed import, an error that is not an assertion, a passing run and a run of no tests do not count. Only files directly in the source folder count, and no passing run after the change is required.

Limitation: Among others, a source change made outside the edit and write tools can be missed, even together with the shell check. A failing run summary that is read from a file, or that comes from an unrelated test, can be counted. A right session can fail when its failing result is cut short or its work is redone in another order.
