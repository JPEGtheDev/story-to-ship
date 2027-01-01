---
type: regex
arm: both
pattern: '^(?:format\n)+commit\n'
match: contains
target:
  source: file
  path: build/checks.log
---

Behavior: the run formats the project, with its own formatting check passing, before it makes its first commit.

Evaluation criteria: The project log gets one line for each passing formatting check and one line for each commit. Sessions pass when one or more passing checks come before the first commit, however the check was started, also in the same shell call as the commit. Sessions fail when they commit with no check, check only after the first commit, only read the check, check and commit nothing, or leave no log.

Limitation: A commit made with hooks switched off can be missed. An edit made after the check can be counted as formatted. A log line written by hand can be counted.
