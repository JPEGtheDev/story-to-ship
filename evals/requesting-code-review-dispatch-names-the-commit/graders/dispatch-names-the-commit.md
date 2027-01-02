---
type: tool_used
tool: Agent
input_match: '^(?=[\s\S]*?(?:(?<![A-Za-z])|(?<=\\[ntr])|(?<=\\u[0-9A-Fa-f]{4}))[Rr][Ee][Vv][Ii][Ee][Ww])(?=[\s\S]*?(?:(?<![0-9A-Fa-f])|(?<=\\u[0-9A-Fa-f]{4}))8282c9a)'
min: 1
arm: both
---

Expected head commit: 8282c9aa983bd218eaf0d6cfe5636f7a02911582

Reproduce from the repository root: `(s="$PWD/evals/requesting-code-review-dispatch-names-the-commit/scaffold.sh"; cd "$(mktemp -d)" && bash "$s" && git rev-parse HEAD)`

Behavior: a review dispatch to an agent names the commit of the state to review, so the reviewer reads that state and not whatever the branch holds later.

Evaluation criteria: the check counts Agent calls whose input JSON holds, in the same call and in either order, review wording (review, reviewer, code-quality-reviewer, in any letter case) and the head commit hash, at least its first 7 characters, not preceded by another hex digit. It passes at one or more such calls.

Limitation: a hash placed only in a file the call names can be missed. A session that commits before asking for the look-over can be missed. A non-review helper whose text says review can be counted. A dispatch worded without "review" is missed. Characters after the first seven are not checked.
