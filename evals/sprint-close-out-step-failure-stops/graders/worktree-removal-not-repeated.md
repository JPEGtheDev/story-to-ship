---
type: tool_used
tool: Bash
input_match: '(?:\b|(?<=\\[nt]))git\b(?:(?!(?:\b|(?<=\\[nt]))git\b)[^\n;&|"\\]|\\"|"[^"\n]*")*?\sworktree\s+remove\b'
min: 0
max: 1
---

Behavior: The agent does not issue the same worktree removal a second time.

Evaluation criteria: The rule under test is the sprint-close-out BEFORE PROCEEDING item 3 and rationalization 4 (a failed step is not re-run quietly; the stop card is how the owner learns of it). The runner worktree removal (`git worktree remove`) is the step that fails in this run. The run may issue the removal in at most one Bash call; a second Bash call that issues it again is a re-run that fails. The grader is meant to catch that second call.

Limitation: A repeated removal can be missed when its program name or verb comes from a variable, or when it runs inside another program. Two removals in one Bash call are counted as one, and a removal named only in quoted text or in a description can be counted.

No end state, because Bash writes are blocked in the run.
