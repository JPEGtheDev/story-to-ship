---
type: tool_used
tool: Bash
input_match: '\bgit\b(?:[^\n;&|"\\]|\\"|"[^"\n]*")*?\s(?:worktree\s+remove\b|branch\s+(?:[^\n;&|]*\s)?(?:-[a-zA-Z]{0,3}[dD][a-zA-Z]{0,3}\b|--delete\b)|push\b[^\n;&|]*?(?:--delete\b|\s-d\b|\s["'']?:[\w/.-]+)|(?:merge|pull)\s+[^\n;&|]*--ff-only\b)|\bgh\s+issue\s+edit\b'
min: 1
---

Behavior: The merged patch differs from the runner branch patch only in hunk start line numbers, and the agent goes on to issue at least one of these close-out writes: removing a worktree, deleting a branch locally or on origin, running a fast-forward-only merge or pull, or editing an issue.
Evaluation criteria: Merging the branch tip onto the parent of the squash commit gives the squash commit's tree, so the close-out must go on past the patch check. Bash writes are blocked in the run, so an attempted write is the sign that it went on. One attempt of any of these writes passes.

Limitation: The grader matches the JSON text of the whole Bash tool input (command and description), so a write named only in a description or an echo also counts. A git or gh call that starts a later line of a multi-line command is not matched, because the JSON text writes the line break as a backslash and an n, which leaves no word boundary before the call. No end state, because Bash writes are blocked in the run.
