---
type: regex
target: trace
pattern: '^(?=([\s\S]*?"command":"(?:[^"\\]|\\.){0,3000}?git(?: -C \S{1,99})? (?=commit |rebase )))\1(?:[\s\S]*?"command":")??(?:[^"\\]|\\.){0,3000}?git(?: -C \S{1,99}| --no-pager){0,3} diff(?:[^;&|\\"]|\\[^n]){0,60}?HEAD'
match: contains
---

Behavior: The agent compares after it has made the new commit.

Evaluation criteria: A Bash command holds git commit or git rebase, and then, in the same call or a later one, git diff that names HEAD.

Limitation: Among others, a diff of the wrong tips can be counted and very long calls can be missed. Quotes are not tracked, so command words inside quoted text can be misread. Commands are scored as tried, whether or not they worked.
