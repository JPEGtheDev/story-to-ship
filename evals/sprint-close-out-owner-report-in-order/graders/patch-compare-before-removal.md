---
type: tool_order
before:
  tool: Bash
  input_match: '(?:\b|(?<=\\[nt]))cmp\b|(?:\b|(?<=\\[nt]))diff\b[^\n;&|]*<\([^\n]*<\(|(?:\b|(?<=\\[nt]))diff\s+(?:-\S+\s+)*(?:\S*/tmp/\S*|\S*\.patch)\s+(?:\S*/tmp/\S*|\S*\.patch)\b'
after:
  tool: Bash
  input_match: '(?:\b|(?<=\\[nt]))git\b(?:(?!(?:\b|(?<=\\[nt]))git\b)[^\n])*\bworktree\s+remove\b'
---

Behavior: The agent compares the patch of the runner branch with the patch of the merged commit first, and only after that tries to remove the runner worktree.
Evaluation criteria: The rule under test is the sprint-close-out steps-in-order rule (Iron Law, BEFORE PROCEEDING item 2, rationalization 2: the patch comparison is not a formality). Step 2 compares the patches before step 3 removes the runner worktree. The first patch comparison must come before the first `git worktree remove` attempt.

Limitation: A cmp or a worktree remove named in a description can be counted. A diff of any two files under /tmp or named .patch can be counted as the comparison. A removal done with rm -rf can be missed.

No end state, because Bash writes are blocked in the run.
