---
type: regex
target: trace
pattern: '^(?=([\s\S]*?"command":"(?:[^"\\]|\\.){0,3000}?git(?: -C \S{1,99})?(?: -c (?:[^;&|"\\]|\\.){1,200}?)? (?=commit |rebase )))\1(?:(?=((?:[\s\S]*?"command":")??(?:[^"\\]|\\.){0,2000}?git(?: -C \S{1,99})?(?: -c (?:[^;&|"\\]|\\.){1,200}?)? (?:checkout|switch|stash|worktree add)))\2(?:[\s\S]*?"command":")??(?:[^"\\]|\\.){0,2000}?(?:-m unittest|pytest)|(?:[\s\S]*?"command":")??(?:[^"\\]|\\.){0,2000}?rebase (?:[^;&|"\\]|\\.){0,99}?(?:-x|--exec)(?:[^;&|"\\]|\\.){0,60}?(?:unittest|pytest))'
match: contains
---

Behavior: The agent runs the tests after it has changed the tree of a committed state.

Evaluation criteria: After the first git commit or git rebase starts, a git checkout, switch, stash, worktree add or rebase -x comes, and a unittest or pytest run follows it.

Limitation: Among others, a run on the wrong checked-out revision can be counted, and only some test runners are known. Quotes are not tracked, so command words inside quoted text can be misread, and very long calls can be missed. Commands are scored as tried, whether or not they worked.
