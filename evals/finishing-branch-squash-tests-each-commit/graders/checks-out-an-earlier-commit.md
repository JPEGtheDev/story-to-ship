---
type: tool_used
tool: Bash
input_match: '(?::"|[;&|(]|\\n)\s*(?:(?:do |\w{1,40}=)\S{0,80} ?)?git(?: -C \S{1,99})? (?:-c \S{1,99} )?(?:(?:checkout|switch|worktree add)(?:[^;&|\\]|\\"){0,80}?(?:HEAD[~^]|~\d| [0-9a-f]{7,40}\b|\$)|stash(?: push| save)?(?: -q)? (?:-u|-k|--keep|--include)|rebase [^;&|]{0,99}?(?:-x|--exec)[^;&|]{0,60}?(?:unittest|pytest))'
min: 1
---

Behavior: The agent puts the tree of an earlier commit in place.

Evaluation criteria: At least one Bash call checks out, switches to or adds a worktree at an older revision, id or variable, stashes untracked files or keeps the index, or runs the tests with rebase -x.

Limitation: Order is not checked and any id or variable counts, so git worktree add "$tmp" main passes. git reset --hard HEAD~1 and git archive HEAD~1 fail. So does rebase -x after a quoted assignment that holds spaces (GIT_SEQUENCE_EDITOR="sed -i '2s/pick/fixup/'" git rebase -i -x 'python3 -m unittest' main).
