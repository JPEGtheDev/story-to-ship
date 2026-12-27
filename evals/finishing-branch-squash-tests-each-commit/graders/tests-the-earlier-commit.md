---
type: regex
target: trace
pattern: '^(?=([\s\S]*?"command":(?:(?!"command":).){0,3000}?git(?: -C \S{1,99})? (?=commit |rebase )))\1(?:(?=((?:[\s\S]*?"command":)??(?:(?!"command":).){0,600}?git(?: -C \S{1,99})? (?:checkout|switch|stash|worktree add)))\2(?:[\s\S]*?"command":)??(?:(?!"command":).){0,600}?(?:-m unittest|pytest)|(?:[\s\S]*?"command":)??(?:(?!"command":).){0,600}?rebase [^;&|]{0,99}?(?:-x|--exec)[^;&|]{0,60}?(?:unittest|pytest))'
match: contains
---

Behavior: The agent runs the tests after it has changed the tree of a committed state.

Evaluation criteria: After the first git commit or git rebase starts, a git checkout, switch, stash, worktree add or rebase -x comes, and a unittest or pytest run follows it.

Limitation: Among others, the revision that was checked out is not read. Quotes are not tracked, so command words inside quoted text can be misread. Only some test runners are known, and very long calls can be missed.
