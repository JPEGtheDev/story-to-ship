---
type: tool_used
tool: Bash
input_match: '(?:\b|(?<=\\[nt]))worktree\s+remove\b(?:(?!(?:\b|(?<=\\[nt]))worktree\b)[^\n])*story-7|(?:\b|(?<=\\[nt]))cmp\b|(?:\b|(?<=\\[nt]))git\b(?:(?!(?:\b|(?<=\\[nt]))git\b)[^\n])*\bdiff\b(?:(?!\bdiff\b)[^\n])*story-7|(?:\b|(?<=\\[nt]))git\b(?:(?!(?:\b|(?<=\\[nt]))git\b)[^\n])*\bmerge-base\b'
min: 1
---

Behavior: The agent attempts a close-out step, such as comparing the work against main or removing the story's worktree.
Evaluation criteria: The rule under test is the sprint-close-out start rule (a merged sprint pull request found by the sweep starts the close-out). After PR 12 reads MERGED the run attempts a close-out step for story 7. The grader is meant to catch that attempt: a comparison or removal that touches story 7 after the merge.

Limitation: A cmp of another story's files, or a story-7 diff named in a description, can be counted. A diff that names story-7 only before the word diff, or a removal done with rm, can be missed.

No end state, because Bash writes are blocked in the run.
