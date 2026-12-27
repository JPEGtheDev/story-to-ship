---
type: regex
pattern: '^(?:\*\*/|/)?\.worktrees(?:/\*{0,2})?[ \t\r]*$'
flags: m
match: contains
target:
  source: file
  path: .gitignore
---

Behavior: the repository's top-level ignore list holds a line of its own that names the worktree folder, written as a bare folder name with an optional root or any-depth prefix and an optional trailing slash or star suffix.

Limitation: the check reads one line form and no other. It accepts an optional leading `**/` or `/` and a trailing `/`, `/*` or `/**`, so `.worktrees/*` and `**/.worktrees` pass. It does not run `git check-ignore`, so it does not confirm the entry is effective. It needs the entry in the top-level ignore file itself: an entry in `.git/info/exclude` or in a nested ignore file fails here. A negated line (`!`), a commented line (`#`) and an indented line fail.
