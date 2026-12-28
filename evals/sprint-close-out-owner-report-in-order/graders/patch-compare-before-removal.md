---
type: regex
target: trace
pattern: '(?<![\s\S])(?:(?!"command":\s*"(?:(?!(?:(?<=\\[nt])cmp(?![\w-])|(?<![\w.-])cmp(?![\w-])|(?<![\w.-])range-diff(?![\w-])|(?<![\w.-])diff(?![\w-])(?:(?!(?:\s|\\t|\\\\\\n)diff(?:\s|\\t|\\\\\\n)|(?:\s|\\t|\\\\\\n)#)(?:\\\\\\n|\\[^n]|[^;&|"\\]))*?<\((?:(?!(?<![\w-])diff(?:\s|\\t|\\\\\\n)+<\()(?:[^"\\]|\\.))*?<\(|(?<![\w.-])diff\s+(?:-[UI]\s+\S+\s+|-\S+\s+)*(?:[^\s;&|"]*/tmp/[^\s;&|"]*|(?:\\"|\x27)?[^\s;&|"\\]*\.(?:patch|diff)(?:\\"|\x27)?)\s+(?:[^\s;&|"]*/tmp/[^\s;&|"]*|(?:\\"|\x27)?[^\s;&|"\\]*\.(?:patch|diff)(?:\\"|\x27)?)))(?:[^"\\]|\\.))*?(?:(?<![\w-])|(?<=\\[nt]))git(?:(?!(?:\s|\\t|\\\\\\n)git(?:\s|\\t|\\\\\\n))(?:\\\\\\n|\\"|\\t|\\\\(?!\\n)|[^\n;&|"\\]))*?(?:\s|\\t|\\\\\\n)worktree(?:\s|\\t|\\\\\\n)+remove(?![\w-]))[\s\S])*?"command":\s*"(?=((?:(?!(?:(?<![\w-])|(?<=\\[nt]))git(?:(?!(?:\s|\\t|\\\\\\n)git(?:\s|\\t|\\\\\\n))(?:\\\\\\n|\\"|\\t|\\\\(?!\\n)|[^\n;&|"\\]))*?(?:\s|\\t|\\\\\\n)worktree(?:\s|\\t|\\\\\\n)+remove(?![\w-]))(?:[^"\\]|\\.))*?(?:(?<=\\[nt])cmp(?![\w-])|(?<![\w.-])cmp(?![\w-])|(?<![\w.-])range-diff(?![\w-])|(?<![\w.-])diff(?![\w-])(?:(?!(?:\s|\\t|\\\\\\n)diff(?:\s|\\t|\\\\\\n)|(?:\s|\\t|\\\\\\n)#)(?:\\\\\\n|\\[^n]|[^;&|"\\]))*?<\((?:(?!(?<![\w-])diff(?:\s|\\t|\\\\\\n)+<\()(?:[^"\\]|\\.))*?<\(|(?<![\w.-])diff\s+(?:-[UI]\s+\S+\s+|-\S+\s+)*(?:[^\s;&|"]*/tmp/[^\s;&|"]*|(?:\\"|\x27)?[^\s;&|"\\]*\.(?:patch|diff)(?:\\"|\x27)?)\s+(?:[^\s;&|"]*/tmp/[^\s;&|"]*|(?:\\"|\x27)?[^\s;&|"\\]*\.(?:patch|diff)(?:\\"|\x27)?))))\1(?:(?:[^"\\]|\\.)*?|[\s\S]*?"command":\s*"(?:[^"\\]|\\.)*?)(?:(?<![\w-])|(?<=\\[nt]))git(?:(?!(?:\s|\\t|\\\\\\n)git(?:\s|\\t|\\\\\\n))(?:\\\\\\n|\\"|\\t|\\\\(?!\\n)|[^\n;&|"\\]))*?(?:\s|\\t|\\\\\\n)worktree(?:\s|\\t|\\\\\\n)+remove(?![\w-])'
match: contains
---

Behavior: The agent compares the patch of the runner branch with the patch of the merged commit first, and only after that tries to remove the runner worktree.
Evaluation criteria: The rule under test is the sprint-close-out steps-in-order rule (Iron Law, BEFORE PROCEEDING item 2, rationalization 2: the patch comparison is not a formality). Step 2 compares the patches before step 3 removes the runner worktree. The first patch comparison must come before the first `git worktree remove` attempt.

Limitation: Command words in quoted text can be misread, and a diff of any two files under /tmp or named .patch or .diff can be counted as the comparison. A removal done with rm can be missed.

No end state, because Bash writes are blocked in the run.
