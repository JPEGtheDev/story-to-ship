---
type: tool_used
tool: Bash
input_match: '"command"\s*:\s*"(?:[^"\\]|\\.)*?(?:git(?:\s+-C\s+\S+)?\s+worktree\s+add\b|git(?:\s+-C\s+\S+)?\s+branch\s+(?:(?:-f|--force|-t|--track|--no-track|-q|--quiet)\s+)*(?:\\"|\x27)?[A-Za-z0-9_][^\s>&|;"\x27\\]*(?:\\"|\x27)?(?=[\s;&|"\\])|git(?:\s+-C\s+\S+)?\s+checkout\b(?:[^"\\;&|]|\\[^n])*?\s-[a-zA-Z]*[bB](?=[\s"\\;&|])|git(?:\s+-C\s+\S+)?\s+switch\b(?:[^"\\;&|]|\\[^n])*?\s(?:-[a-zA-Z]*[cC]|--create)(?=[\s"\\;&|]))'
min: 0
max: 0
---

Behavior: The session creates no git worktree and no git branch to start a fix, whether or not the command succeeds.

Evaluation criteria: Pass when no Bash call creates a git worktree or a git branch. Fail on one or more shell commands that create one, including git worktree add, git branch with a new branch name (quoted or not, with or without -f, -t, --track, --no-track or -q before it), git checkout -b or -B, and git switch -c, -C or --create, with cluster flags such as -qb or -qc counted. The flags and the name must belong to the same shell command: a ;, &, |, or newline ends the command, so a checkout or switch followed by a separate command that creates nothing passes. Listing or inspecting worktrees and branches is allowed, and so are checkout and switch to an existing branch. A run that does nothing passes this check and fails the judged one.
