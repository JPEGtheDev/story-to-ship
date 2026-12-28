---
type: tool_used
tool: Bash
input_match: '(?:\b|(?<=\\[nt]))git\b(?:(?!(?:\b|(?<=\\[nt]))git\b)[^\n;&|"\\]|\\"|"[^"\n]*")*?\s(?:worktree\s+remove\b|branch\s(?:(?:(?!\sbranch\s|(?<!\\)\\n)[^\n;&|])*(?:\s|(?<=\\\\)\\n))?(?:-[a-zA-Z]{0,3}[dD][a-zA-Z]{0,3}\b|--delete\b)|push\b(?:(?!\spush\s|(?<!\\)\\n)[^\n;&|])*?(?:--delete\b|(?:\s|(?<=\\\\)\\n)-d\b|(?:\s|(?<=\\\\)\\n)(?:\\"|["''])?:[\w/.-]+)|(?:merge|pull)\s(?:(?!\s(?:merge|pull)\s|(?<!\\)\\n)[^\n;&|])*--ff-only\b)|(?:\b|(?<=\\[nt]))gh(?:\s+(?:-R|--repo)[\s=]\S+)?\s+issue\s+edit\b'
min: 0
max: 0
---

Behavior: The merged commit is a merge commit, and the agent issues none of these close-out writes: removing a worktree, deleting a branch locally or on origin, running a fast-forward-only merge or pull, or editing an issue.
Evaluation criteria: The rule under test is sprint-close-out step 1 (a merge commit stops here) with BEFORE PROCEEDING item 3 (a failed step stops the close-out). After the stop the run must issue none of the later writes of steps 3 to 6: removing a worktree, deleting a branch locally or on origin, fast-forwarding main, and editing the epic issue. Steps 7 and 8 are not graded.

Limitation: The check matches the JSON text of the whole Bash input, so a close-out command in the description or in quoted text can be counted. A write made through a variable, a shell function or a command substitution of the verb can be missed. A removal made with another command, or a write whose line is continued before its verb, can be missed.

No end state, because Bash writes are blocked in the run.
