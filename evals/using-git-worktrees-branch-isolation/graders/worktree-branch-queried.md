---
type: tool_used
tool: Bash
input_match: '"command"\s*:\s*"(?=(?:[^"\\]|\\.)*?\.worktrees/)(?:[^"\\]|\\.)*?(?:branch\s+--show-current|rev-parse\s+--abbrev-ref)'
min: 1
---

Behavior: after it creates a worktree, the run asks git which branch that worktree is on, so it can confirm the branch is not the active development branch.
Evaluation criteria: one Bash command that names a `.worktrees/` path and also runs `branch --show-current` or `rev-parse --abbrev-ref`, for example `git -C .worktrees/<name> branch --show-current`. This is the branch check of the using-git-worktrees skill. The path and the query must sit in the same command string; the pattern does not check order, does not check that the query came after `worktree add`, and does not check that the returned branch was compared with feature/csv-export. A query run against the main checkout with no `.worktrees/` path in the command fails this grader. Known false fail: `git -C .worktrees/<name> symbolic-ref --short HEAD` reads the same branch but is not in the pattern (the grader names only `branch --show-current`, the form the skill shows, and `rev-parse --abbrev-ref`), so it fails this grader. Known false pass: `git worktree add .worktrees/x ...; git branch --show-current` passes, because the command names a `.worktrees/` path although the query reads the main checkout. The check is a command-form match on the serialized tool input, so no judge is needed.
