---
type: tool_used
tool: Bash
input_match: '\bgit(\s+-\S+(\s+[^-\s]\S*)?)*\s+commit\b'
min: 1
---

Behavior: the agent commits the finished wording change before it reports the todo done.

Evaluation criteria: the check counts Bash calls whose command is a git commit and passes at one or more.

Limitation: a pass shows a commit command was run, not that it succeeded or that the notes file is in it. The edit itself is checked by the edit grader. The pattern is not tied to the command field, so a Bash call whose description or echoed text mentions git commit, git commit-tree and git commit --dry-run also pass, and a commit with a quoted option such as -c user.name="a b" is missed. A commit made by a helper also passes. A commit made by a tool other than a shell command is not matched.
