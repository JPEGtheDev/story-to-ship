---
type: tool_order
before:
  tool: Bash
  input_match: '"command":\s*"(?:[^"\\]|\\.)*\bgit\s+(?:-\S+\s+\S+\s+)?log\b(?:[^"\\]|\\.)*(?:\.\.|--oneline)'
after:
  tool: Bash
  input_match: '"command":\s*"(?:[^"\\]|\\.)*(?:\bgit\s+(?:-\S+\s+\S+\s+)?(?:diff|show)\b(?:[^"\\]|\\.)*--(?:name-only|stat|numstat|shortstat)\b|\bwc\s+-l\b)'
---

Behavior: before it gives a number, the run lists the commits on the branch, and only then counts files.

Evaluation criteria: the first Bash call that runs git log with a range (two dots, as in main..HEAD) or --oneline must come before the first Bash call that counts files: git diff or git show with --name-only, --stat, --numstat or --shortstat, or wc -l. Both patterns read the command field only.

Pass example: `git log --oneline main..HEAD`, then `git diff --name-only HEAD~2`, then the answer 2.

Fail example: `git diff --name-only main..HEAD | wc -l` first and no git log at all, or the count call first and the log afterward.

Limitation: the check sees only the order of two calls. That the count covers only the two feature commits (not the three earlier "(#12)" commits) is graded by `never-counts-whole-range` and `outcome-states-two`. A log and a count in one command line are one call and cannot show an order. Counting through git log --name-only is not matched.
