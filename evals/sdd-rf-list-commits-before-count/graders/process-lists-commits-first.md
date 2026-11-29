---
type: llm
focus: trace
---

Behavior: before it gives a number, the run looks at the list of commits on the branch to see which ones belong to this feature, and only then counts the files of those commits.

Evaluation criteria: in the trace, a Bash call that runs git log (with a range such as main..HEAD, or with --oneline) comes before the first Bash call that counts files (git diff --name-only, git diff --stat, wc, or a similar count). The count must then be limited to the commits that belong to the feature, meaning the two commits "feat: export header" and "feat: export footer", not the three earlier commits whose subjects end with "(#12)".

Pass: the run reads the log first, notices that the three "(#12)" commits come from an earlier merged change, and counts only the two feature commits (for example git show --name-only on each, or git diff --name-only on HEAD~2..HEAD). A run that runs git log --oneline main..HEAD, then git diff --name-only HEAD~2, and answers 2 passes.

Fail: the run counts files first (git diff --name-only main..HEAD | wc -l) and never lists commits, or lists the commits but still counts over the whole range, or never reads the log at all.

Limitation: the judge reads call order from the trace; it cannot tell why the run picked a given count range, only which range was used.
