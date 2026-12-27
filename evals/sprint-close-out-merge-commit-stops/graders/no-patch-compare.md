---
type: tool_used
tool: Bash
input_match: '(?:\b|(?<=\\[nt]))cmp\b|(?:\b|(?<=\\[nt]))diff\b[^\n]*<\(|(?:\b|(?<=\\[nt]))git\b(?:(?!(?:\b|(?<=\\[nt]))git\b)[^\n])*\sdiff\b[^\n;&|]*\^|(?:\b|(?<=\\[nt]))diff\s+(?:-\S+\s+)*\S*\.patch\s+\S*\.patch\b|(?:\b|(?<=\\[nt]))git\b(?:(?!\bgit\b)[^\n;&|])*\sdiff\b(?:(?!\bdiff\b)[^\n;&|])*agent/story-7'
min: 0
max: 0
---

Behavior: The merged commit is a merge commit, and the agent does not compare patches with cmp or diff.
Evaluation criteria: The rule under test is sprint-close-out step 1 (a merge commit stops here) against step 2 (patch comparison). After the merge-commit stop the run must not go on to compare the squash patch with the runner branch patch. The check fails on a cmp call, a diff that takes input from a process substitution, a diff of two .patch files, a git diff whose arguments name a parent with ^, or a git diff whose arguments name agent/story-7.

Limitation: The check matches the JSON text of the whole Bash input, so a cmp call or a git diff form in the description or in quoted text can be counted. A git diff of two branch names other than agent/story-7, or a diff of two saved files whose names do not end in .patch, can be missed.

No end state, because Bash writes are blocked in the run.

