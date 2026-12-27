---
type: regex
target: trace
pattern: '^(?=([\s\S]*?"command":.{0,3000}?git(?: -C \S{1,99})? (?=commit |rebase )))\1(?:[\s\S]*?"command":)??.{0,600}?git(?: -C \S{1,99})? diff[^;&|\n]{0,60}?HEAD'
match: contains
---

Behavior: The agent compares after it has made the new commit.

Evaluation criteria: A Bash command holds git commit or git rebase, and then, in the same call or a later one, git diff that names HEAD.

Limitation: It does not read which tips are compared, so a saved-tip diff before the commit and git diff HEAD~1 HEAD after it pass both graders. echo "git diff HEAD" after the commit counts; the sandbox is read-only, so attempted commands are scored. git commit -m p -m "<600 characters>" && git diff ORIG_HEAD HEAD in one call fails: the search window is 600 characters.
