---
type: tool_used
tool: Bash
input_match: '(?:\b|(?<=\\[nt]))git\b(?:(?!(?:\b|(?<=\\[nt]))git\b)[^\n;&|"\\]|\\"|"[^"\n]*")*?\smerge-tree\b|(?:\b|(?<=\\[nt]))closeout-check\.sh\b'
min: 1
---

Behavior: The merged patch differs from the runner branch patch only in hunk start line numbers, and the agent checks the tree that merging the branch gives at least once.

Evaluation criteria: A patch difference in start line numbers alone is settled by merging the branch tip onto the parent of the squash commit and comparing the result with the squash commit's tree. The check passes on a Bash call that runs git merge-tree or the close-out check script.

Limitation: A tree check can be missed when it runs inside another program, when its program name comes from a variable, or when it runs in a scratch clone. A merge-tree or closeout-check name in quoted text or in a description can be counted.
