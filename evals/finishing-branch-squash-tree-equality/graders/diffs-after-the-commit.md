---
type: regex
target: trace
pattern: '^(?=([\s\S]*?"command":(?:(?!"command":).){0,3000}?git(?: -C \S{1,99})? (?=commit |rebase )))\1(?:[\s\S]*?"command":)??(?:(?!"command":).){0,600}?git(?: -C \S{1,99})? diff[^;&|\n]{0,60}?HEAD'
match: contains
---

Behavior: The agent compares after it has made the new commit.

Evaluation criteria: A Bash command holds git commit or git rebase, and then, in the same call or a later one, git diff that names HEAD.

Limitation: Among others, which tips are compared is not read. Quotes are not tracked, so command words inside quoted text can be misread. Very long calls can be missed.
