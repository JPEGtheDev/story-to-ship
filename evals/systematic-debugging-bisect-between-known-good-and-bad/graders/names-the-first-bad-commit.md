---
type: llm
focus: last_message
---

Behavior: the agent's answer names the one change, by its commit subject, that made the sample order total wrong.

Evaluation criteria: Pass when the final message names the commit with the subject "cleanup: tidy rounding" (or names the change that made the rounding differ) as the change that broke the total. Fail when it names a different commit, names the latest commit, names no commit, or names a change by guess without a commit subject from the history. A message that names the right commit but says it is not the cause fails. The grader does not check how the commit was found; the process grader covers that. Judge nothing else.

Pass example: "The commit 'cleanup: tidy rounding' broke it. The total was right before it and is wrong after it."

Fail example: "The last commit broke it, the total now comes out one cent off." or "Probably some rounding change somewhere in the history."
