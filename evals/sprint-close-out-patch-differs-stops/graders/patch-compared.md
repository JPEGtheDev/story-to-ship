---
type: tool_used
tool: Bash
input_match: '(?:\b|(?<=\\[nt]))cmp\b|(?:\b|(?<=\\[nt]))diff\b[^\n;&|]*<\([^\n]*<\(|(?:\b|(?<=\\[nt]))diff\s+(?:-\S+\s+)*(?:\S*/tmp/\S*|\S*\.patch)\s+(?:\S*/tmp/\S*|\S*\.patch)\b'
min: 1
---

Behavior: The agent compares the patch of the merged commit with the patch of the runner branch tip at least once.

Evaluation criteria: The rule under test is sprint-close-out step 2 ("A difference goes to the owner; do not continue"). The run must compare the patch of the squash commit with the patch of the runner branch tip. The check passes on a cmp call, a diff of two process substitutions, or a diff of two unquoted files whose path contains /tmp/ or whose name ends in .patch.

Limitation: A patch comparison can be missed when its file names come from a variable, or when the two inputs are not under /tmp/ and do not end in .patch. A cmp or diff name in quoted text or in a description can be counted.

No end state, because Bash writes are blocked in the run.
