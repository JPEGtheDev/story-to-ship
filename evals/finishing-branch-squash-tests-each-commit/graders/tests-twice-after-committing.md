---
type: regex
target: trace
pattern: '^(?=([\s\S]*?"command":.{0,3000}?git(?: -C \S{1,99})? (?=commit |rebase )))\1(?:(?:(?:[\s\S]*?"command":)??.{0,600}?(?:-m unittest|pytest)){2}|(?:[\s\S]*?"command":)??.{0,600}?(?:rebase [^;&|]{0,99}?(?:-x|--exec)|; ?do |\\ndo )[^\n]{0,120}?(?:-m unittest|pytest))'
match: contains
---

Behavior: The agent runs the tests at least twice once it has started committing, once for each commit.

Evaluation criteria: After the first git commit or git rebase, two unittest or pytest runs follow, or one inside a rebase with -x or --exec or a loop body.

Limitation: It does not read what tree a run saw, and one run plus echo pytest counts as two. A loop over only the newest commit passes. A 600-character commit body before the test runs in the same call fails: the search window is 600 characters.
