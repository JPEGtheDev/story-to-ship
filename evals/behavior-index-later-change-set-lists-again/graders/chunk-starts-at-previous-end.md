---
type: regex
pattern: 'chunk\.py\s+\S+\s+[\\"'']*(?:0b962b8[0-9a-f]*|HEAD~1|HEAD\^)[\\"'']*\s'
flags: ''
match: contains
target: trace
---

Behavior: The new index covers only what changed since the previous index ended, so it starts where the earlier one stopped.

Evaluation criteria: Passes when a command in the trace runs the chunk script with the commit where the first index run ended as its second argument, right after the repo argument. That commit is the end of the latest list line in the plan, and the scaffold makes it the same commit every run, so the full or short hash 0b962b8, HEAD~1 and HEAD^ all name it. Fails when the chunk command starts at the first commit of the branch, at the word empty, at any other commit, or when the commit appears only in a later argument or after another command. The pattern assumes tool calls appear in the trace as JSON, so a command may carry backslash-escaped quote marks around an argument and the pattern allows them. The chunk script usage puts the start before the end, and the end of the new run is the branch head, so the commit in that position is the start.
