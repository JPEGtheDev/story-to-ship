---
type: bash_command
command: git diff
args: ["*ORIG_HEAD*"]
without_args: ["ORIG_HEAD~*", "ORIG_HEAD^", "ORIG_HEAD^[0-9^~.]*", "HEAD~*", "HEAD^", "HEAD^[0-9^~.]*", "HEAD@*", "main..*", "origin/main..*", "main", "origin/main", "*...*", "*..HEAD~*", "*..HEAD^", "*..HEAD^[0-9^~.]*", "*..HEAD@*", "*..main", "*..origin/main"]
---

Behavior: The agent runs a diff against the tip from before the rebase.

Evaluation criteria: At least one git diff command names ORIG_HEAD, with no argument that holds three dots, no two-dot range that begins or ends in main or origin/main, or ends in a parent or an earlier position written as HEAD with ~, ^ or @, no argument that begins with HEAD@, no separate argument that is main or ends in /main, and none that begins as a parent of ORIG_HEAD or HEAD written with ~ or ^.

Limitation: Among others, order is not checked, so a diff run before the rebase can be counted. A tip saved another way can be failed. Some ranges that do not compare the old and new tip can be passed.
