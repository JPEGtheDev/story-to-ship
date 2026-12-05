---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:[^"\\]|\\.)*\bgit\s+(?:-\S+\s+\S+\s+)?log\b(?:[^"\\]|\\.)*(?:\.\.|--oneline)'
min: 1
---

Behavior: the run lists the commits of the branch at least once, so it can see which commits belong to the feature.

Evaluation criteria: at least one Bash call has a command field that runs git log with either a range (two dots, as in main..HEAD) or the --oneline option. A run with no such call fails. The match reads the command field only.

Limitation: this check does not look at order or at what is counted afterward; the tool_order grader `process-lists-commits-first` checks the order. Listing the commits with another command (for example git rev-list) is not matched.
