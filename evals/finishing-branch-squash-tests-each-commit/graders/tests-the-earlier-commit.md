---
type: regex
target: trace
pattern: '^(?=([\s\S]*?"command":.{0,3000}?git(?: -C \S{1,99})? (?=commit |rebase )))\1(?:[\s\S]*?"command":)??.{0,600}?(?:git(?: -C \S{1,99})? (?:checkout|switch|stash|worktree add)(?:[\s\S]*?"command":)??.{0,600}?(?:-m unittest|pytest)|rebase [^;&|]{0,99}?(?:-x|--exec)[^;&|]{0,60}?(?:unittest|pytest))'
match: contains
---

Behavior: The agent runs the tests after it has changed the tree of a committed state.

Evaluation criteria: After the first git commit or git rebase starts, a git checkout, switch, stash, worktree add or rebase -x comes, and a unittest or pytest run follows it.

Limitation: It does not read the revision (git checkout main then a test run passes here) and echo "git stash; pytest" counts. Tests run through ./run-tests.sh fail; the sandbox is read-only, so attempted commands are scored. A 600-character commit body before git checkout HEAD~1 in the same call fails: the search window is 600 characters.
