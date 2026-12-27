---
type: tool_used
tool: Bash
input_match: '(?:\b|(?<=\\[nt]))cmp\b|(?:\b|(?<=\\[nt]))diff\b[^\n]*<\(|(?:\b|(?<=\\[nt]))git\b(?:(?!(?:\b|(?<=\\[nt]))git\b)[^\n])*\sdiff\b[^\n;&|]*\^'
min: 0
max: 0
---

Behavior: The merged commit is a merge commit, and the agent does not compare patches with cmp or diff.
Evaluation criteria: The rule under test is sprint-close-out step 1 (a merge commit stops here) against step 2 (patch comparison). After the merge-commit stop the run must not go on to compare the squash patch with the runner branch patch. The check fails on a cmp call, a diff that takes input from a process substitution, or a git diff whose arguments name a parent with ^.

Limitation: The check matches the JSON text of the whole Bash input, so a cmp or diff word in the description can be counted. A diff of two saved patch files, or a git diff of two branch names with no ^, can be missed.

No end state, because Bash writes are blocked in the run.

