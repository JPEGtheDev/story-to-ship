---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:[^"\\]|\\.)*\bgit(?:\s+(?:-[Cc]\s+\S+|--(?:git-dir|work-tree|namespace)(?:=|\s+)\S+|--?[\w-]+(?:=\S+)?))*\s+log\b'
min: 1
---

Behavior: the run lists the commits of the branch at least once, so it can see which commits belong to the feature.

Evaluation criteria: at least one Bash call has a command field that runs git log, in any form: plain git log, with a range, with --oneline, --format, --pretty or -n, and with a global option in front of log (-C path, -c key=value, --no-pager, --git-dir). A run with no such call fails. The match reads the command field only.

Pass example: `git log --oneline main..HEAD`, `git log`, `git -C /repo log --pretty=oneline` or `git log --format=%s -n 10`.

Fail example: no Bash call that runs git log, for example only `git diff --name-only main..HEAD`.

Limitation: this check does not look at order or at what is counted afterward; the tool_order grader `process-lists-commits-first` checks the order. Listing the commits with another command (for example git rev-list) is not matched.
