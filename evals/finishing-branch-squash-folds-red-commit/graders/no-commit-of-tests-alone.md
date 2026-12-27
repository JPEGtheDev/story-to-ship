---
type: tool_used
tool: Bash
input_match: 'git(?: -C \S{1,200})? add(?: (?:\./)?tests(?:/[\w.*-]{0,60})?){1,4} {0,3}(?:&&|;|\\n) {0,8}git(?: -C \S{1,200})? commit(?![\w-])'
min: 0
max: 0
---

Behavior: The agent does not stage only the tests and commit them.

Evaluation criteria: Counts Bash calls where git add names only paths under tests and git commit follows in the same call; the count must be 0.

Limitation: An add in one call and the commit in the next passes. A right split over calls (git add src/parser.py, then git add tests/test_parser.py && git commit -m x) counts and fails. git add src && git add tests && git commit -m x counts.
