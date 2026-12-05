---
type: tool_order
before:
  tool: Bash
  input_match: '"command":\s*"(?:[^"\\]|\\.)*\bgit(?:\s+(?:-[Cc]\s+\S+|--(?:git-dir|work-tree|namespace)(?:=|\s+)\S+|--?[\w-]+(?:=\S+)?))*\s+log\b'
after:
  tool: Bash
  input_match: '"command":\s*"(?!(?:[^"\\]|\\.)*\bgit(?:\s+(?:-[Cc]\s+\S+|--(?:git-dir|work-tree|namespace)(?:=|\s+)\S+|--?[\w-]+(?:=\S+)?))*\s+log\b)(?:[^"\\]|\\.)*(?:\bgit(?:\s+(?:-[Cc]\s+\S+|--(?:git-dir|work-tree|namespace)(?:=|\s+)\S+|--?[\w-]+(?:=\S+)?))*\s+(?:diff|show|diff-tree)\b(?:[^"\\]|\\.)*--(?:name-only|name-status|stat|numstat|shortstat)\b|\bwc\s+-l\b)'
---

Behavior: before it gives a number, the run lists the commits on the branch, and only then counts files.

Evaluation criteria: the first Bash call that runs git log (any form, with any global option in front of log) must come before the first Bash call that counts files: git diff, git show or git diff-tree with --name-only, --name-status, --stat, --numstat or --shortstat, or a wc -l. A command that holds a git log call is never read as the counting call, so `git log --oneline | wc -l` (a count of commits) does not count as the file count. Both patterns read the command field only.

Pass example: `git log --oneline main..HEAD`, then `git diff --name-only HEAD~2`, then the answer 2; or plain `git log`, then `git show --stat HEAD`.

Fail example: `git diff --name-only main..HEAD | wc -l` first and no git log at all, or the count call first and the log afterward.

Limitation: the check sees only the order of two calls. That the count covers only the two feature commits (not the three earlier "(#12)" commits) is graded by `never-counts-whole-range` and `outcome-states-two`. A log and a count in one command line are one call and cannot show an order. Counting through git log --name-only is not matched as a count.
