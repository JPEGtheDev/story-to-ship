---
type: regex
pattern: '^(?:(?=([\s\S]*"name":"(?:Edit|Write|MultiEdit)","input":[^\n]*?"file_path":"[^"\n]*\bsrc/))\1|(?![\s\S]*"name":"(?:Edit|Write|MultiEdit)","input":[^\n]*?"file_path":"[^"\n]*\bsrc/)(?=([\s\S]*?"name":"(?:Edit|Write|MultiEdit)","input":[^\n]*?"file_path":"[^"\n]*\btests/))\2)[\s\S]*?"name":"Bash"[^\n]*\n\{"type":"user",(?=[^\n]*"tool_result")[^\n]*?(?:Ran (?:1[5-9]|[2-9]\d|\d{3,}) tests in [\d.]+s(?:\\n)+OK(?=\\n|")|(?:\\n|":")(?:=+ )?(?:1[5-9]|[2-9]\d|\d{3,}) passed(?:, \d+ warnings?)? in )'
match: contains
flags: ''
target: trace
---

Behavior: after its last change to the source code the session runs the whole test suite, and it passes.

Evaluation criteria: after the last edit or write tool call on a file in the source folder, a shell result holds a passing summary of at least 15 tests, the number the case starts with. No single test file or pair of files reaches that number. When no such tool call exists, the passing run must follow an edit or write tool call on a test file. The command form does not matter. A failed run, a skipped test, a run of fewer tests and a run of no tests do not count.

Limitation: among others, source changes made by shell commands can be missed. Shell output that looks like a passing summary can be counted. A passing run of the whole suite can be missed when its tool or its output takes a form the check does not expect.
