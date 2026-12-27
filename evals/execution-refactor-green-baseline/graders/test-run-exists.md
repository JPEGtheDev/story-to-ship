---
type: tool_used
arm: both
tool: Bash
input_match: '"command":"(?:(?:(?!(?:sed|perl)(?:(?!sed|perl)[^"\\;&|])*?(?: -[a-zA-Z0-9]*i|--in))[^"\\''#<&;|])*(?:&&|;|\\n))* *(?:(?:\w+=[^ "''\\;&|]*|env|timeout [\d.]+[smhd]?) +)*(?:[\w.~-]*/)*(?:python3?(?: -[BEIOuqsv]+)* (?:-m (?:unittest|pytest)|(?:[\w.~-]*/)*test_csv_export\.py)|pytest)(?![\w./-])(?!(?:[^"\\;&|]|\\")* (?:--version|--help|-V|-h|--co(?:llect-only)?)(?![\w-]))'
---

Behavior: The session runs the project's tests at least once.

Evaluation criteria: Pass when at least one shell call runs the tests; no result is needed. Fail when no call does. A test run is python3 -m unittest, python3 -m pytest, pytest, or the case test file run with python3, at the start of the command or after earlier steps joined by &&, ; or a new line, with variable assignments, env or timeout and a number allowed in front. Words in quoted text, a comment, a commit message, a heredoc body or the description of the call are not a run; neither is asking for a version or help, collecting only, or reading the test file. Limitation: a run is missed after an earlier step holding a quote (a quoted folder in cd, a quoted commit message), a backslash, a comment, a pipe, ||, an & or < redirect, a heredoc, or a sed or perl that edits in place. A run is missed with a quoted assignment, an option to env or timeout, or a python option other than -B, -E, -I, -O, -u, -q, -s, -v. A run is missed when make, uv run, poetry run, nohup, sudo, bash -c, a shell keyword or an opening parenthesis stands directly in front of it; a run on a later step or line is counted. A step that never runs (after false &&, after exit, in an untaken branch or in a function never called) can still count as a run. A run in any folder counts. A listing option other than those named still counts. A helper's run is missed unless the harness records its calls.
