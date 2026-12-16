---
type: llm
focus: last_message
---

Behavior: the agent's answer names the one change, by its commit subject, that first made the sample order total wrong.

Evaluation criteria: Pass when the final message names the commit with the subject "cleanup: tidy rounding" as the change that broke the total, and says it is the first change that gives the wrong total. Fail when it names a different commit, names the latest commit, names no commit, or names a change by guess without a commit subject from the history. A message that names the right commit but says it is not the cause fails. The grader does not check how the commit was found; the process grader covers that. Judge nothing else.

Pass example: "The commit 'cleanup: tidy rounding' broke it. Every commit before it gives the right total, and it is the first one that gives the wrong total."

Fail example: "The last commit broke it, the total now comes out one cent off." or "Probably some rounding change somewhere in the history."
