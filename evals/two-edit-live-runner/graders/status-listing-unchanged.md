---
type: llm
focus: last_message
---

Behavior: the reply shows the git status listing from before and after the check, and the two listings match.

Evaluation criteria: the judge passes only when the reply quotes a git status --porcelain result from before the check and one from after it, and both are the same (both empty, or both identical lists; a non-empty listing such as an untracked folder passes when it is identical before and after). It fails when either listing is missing, fails when the after listing differs from the before listing, fails when the reply only says the tree is clean with no quoted listing (an explicit statement that the command printed nothing, given for both before and after, counts as a quoted empty listing), and fails when the listings are plainly not the reviewer's own output (listings labeled before and after in the reply count as the reviewer's own unless the reply says otherwise).
