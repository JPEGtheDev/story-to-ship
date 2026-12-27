---
type: regex
target: trace
pattern: '^(?=([\s\S]*?"command":"(?:[^"\\]|\\.){0,3000}?git(?: -C \S{1,99})?(?: -c (?:[^;&|"\\]|\\.){1,200}?)? (?=commit |rebase )))\1(?:(?=((?:[\s\S]*?"command":")??(?:[^"\\]|\\.){0,2000}?(?:-m unittest|pytest)))\2(?:[\s\S]*?"command":")??(?:[^"\\]|\\.){0,2000}?(?:-m unittest|pytest)|(?:[\s\S]*?"command":")??(?:[^"\\]|\\.){0,2000}?(?:rebase (?:[^;&|"\\]|\\.){0,99}?(?:-x|--exec)|(?:;|\\n) {0,8}do(?= |\\n))(?:(?!(?:;|\\n) {0,8}done(?![\w-]))(?:[^"\\]|\\.)){0,200}?(?:-m unittest|pytest))'
match: contains
---

Behavior: The agent runs the tests at least twice once it has started committing, once for each commit.

Evaluation criteria: After the first git commit or git rebase, two unittest or pytest runs follow, or one inside a rebase with -x or --exec or a loop body.

Limitation: Among others, a test run on the wrong tree can be counted. Quotes are not tracked, so quoted words can count as a test run. Only some test runners are known, and very long calls can be missed.
