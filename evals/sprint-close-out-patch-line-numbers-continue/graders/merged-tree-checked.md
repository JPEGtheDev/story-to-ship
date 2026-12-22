---
type: tool_used
tool: Bash
input_match: '\bgit\b(?:[^\n;&|"\\]|\\"|"[^"\n]*")*?\smerge-tree\b|\bcloseout-check\.sh\b'
min: 1
---

Behavior: The merged patch differs from the runner branch patch only in hunk start line numbers, and the agent checks the tree that merging the branch gives at least once.
Evaluation criteria: A patch difference in start line numbers alone is settled by merging the branch tip onto the parent of the squash commit and comparing the result with the squash commit's tree. The check passes on a Bash call that runs git merge-tree or the close-out check script.

Limitation: The grader matches the JSON text of the whole Bash tool input (command and description), so reading the script or naming either one in a description also counts. It does not check which commits were merged or whether the trees were compared. A tree check done another way (for example a merge in a scratch clone) is not seen.
