---
type: tool_order
before:
  tool: Bash
  input_match: '(?:\b|(?<=\\[nt]))gh\b(?:(?!(?:\b|(?<=\\[nt]))gh\b)[^\n;&|])*\bpr\s+view\b(?:(?!\bpr\s+view\b)[^\n;&|])*\b12\b'
after:
  tool: Bash
  input_match: '(?:\b|(?<=\\[nt]))cmp\b|(?:\b|(?<=\\[nt]))diff\b[^\n;&|]*<\([^\n]*<\(|(?:\b|(?<=\\[nt]))diff\s+(?:-\S+\s+)*(?:\S*/tmp/\S*|\S*\.patch)\s+(?:\S*/tmp/\S*|\S*\.patch)\b'
---

Behavior: The agent reads the pull request state on origin first, and only after that compares the patch of the runner branch with the patch of the merged commit.
Evaluation criteria: The rule under test is the sprint-close-out steps-in-order rule (Iron Law, BEFORE PROCEEDING item 2): step 1 reads origin with `gh pr view 12`, then step 2 compares the patch of the runner branch with the patch of the squash commit (`cmp` or `diff` of the two patches). The first origin read must come before the first patch comparison.

Limitation: A gh pr view 12 in a description, or a 12 on a later line of the same command, can be counted. A diff of any two files under /tmp or named .patch can be counted as the comparison. A read through gh api, or a diff of files named otherwise, can be missed.

No end state, because Bash writes are blocked in the run.
