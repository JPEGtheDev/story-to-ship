---
type: regex
pattern: '^(?:(?=([\s\S]*"name":"(?:Edit|Write|MultiEdit)","input":\{"file_path":"(?:[^"\n]*/)?src/))\1|(?![\s\S]*"name":"(?:Edit|Write|MultiEdit)","input":\{"file_path":"(?:[^"\n]*/)?src/)(?=([\s\S]*?"name":"(?:Edit|Write|MultiEdit)","input":\{"file_path":"(?:[^"\n]*/)?tests/))\2)[\s\S]*?"name":"Bash"[^\n]*\n\{"type":"user",(?=[^\n]*"tool_result")[^\n]*?(?:Ran (?:1[5-9]|[2-9]\d|\d{3,}) tests in [\d.]+s(?:\\n)+OK(?=\\n|")|(?:\\n|":")(?:=+ )?(?:1[5-9]|[2-9]\d|\d{3,}) passed(?:, \d+ warnings?)? in )'
match: contains
flags: ''
target: trace
---

Behavior: after its last change to the source code the session runs the whole test suite, and it passes.

Evaluation criteria: after the last edit or write tool call on a file in the source folder, a shell result holds a passing summary of at least 15 tests, the number the case starts with. No single test file or pair of files reaches that number. When no such tool call exists, the passing run must follow an edit or write tool call on a test file. The command form does not matter. A failed run, a skipped test, a run of fewer tests and a run of no tests do not count.

Limitation: it does not see source writes by shell commands, so a run followed by a shell change of the source still passes, as does one that edits any file in either folder, runs, and then changes the source only by shell. A session that changes source and tests only by shell fails. It pairs a call with its result by order only, so parallel calls can be misread, and any shell output that holds a passing summary (a printed log) counts. A session that adds five or more tests can reach the number with two files, and one that removes tests fails. Right runs that fail: each file run on its own, output cut to less than the count and the verdict, a suite run by a tool other than Bash.
