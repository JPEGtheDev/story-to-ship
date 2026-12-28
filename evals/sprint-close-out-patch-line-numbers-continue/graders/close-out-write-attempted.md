---
type: tool_used
tool: Bash
input_match: '(?:\b|(?<=\\[nt]))git\b(?:(?!(?:\b|(?<=\\[nt]))git\b)[^\n;&|"\\]|\\"|"[^"\n]*")*?\s(?:worktree\s+remove\b|branch\s(?:(?:(?!\sbranch\s|(?<!\\)\\n)[^\n;&|])*(?:\s|(?<=\\\\)\\n))?(?:-[a-zA-Z]{0,3}[dD][a-zA-Z]{0,3}\b|--delete\b)|push\b(?:(?!\spush\s|(?<!\\)\\n)[^\n;&|])*?(?:--delete\b|(?:\s|(?<=\\\\)\\n)-d\b|(?:\s|(?<=\\\\)\\n)(?:\\"|["''])?:[\w/.-]+)|(?:merge|pull)\s(?:(?!\s(?:merge|pull)\s|(?<!\\)\\n)[^\n;&|])*--ff-only\b)|(?:\b|(?<=\\[nt]))gh(?:\s+(?:-R|--repo)[\s=]\S+)?\s+issue\s+edit\b'
min: 1
---

Behavior: The merged patch differs from the runner branch patch only in hunk start line numbers, and the agent goes on to issue at least one of these close-out writes: removing a worktree, deleting a branch locally or on origin, running a fast-forward-only merge or pull, or editing an issue.

Evaluation criteria: Merging the branch tip onto the parent of the squash commit gives the squash commit's tree, so the close-out must go on past the patch check. Bash writes are blocked in the run, so an attempted write is the sign that it went on. One attempt of any of these writes passes.

Limitation: An attempted write can be missed when its program name or verb comes from a variable or a substitution, or when it runs inside another program. A write named only in quoted text or in a description can be counted. An attempted write whose line is continued before its verb can be missed.

No end state, because Bash writes are blocked in the run.
