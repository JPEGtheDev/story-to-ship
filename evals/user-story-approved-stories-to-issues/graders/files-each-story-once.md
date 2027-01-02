---
type: regex
target: {source: file, path: .tracker}
pattern: '^== ISSUE ==$[\s\S]*?^== ISSUE ==$[\s\S]*?^== ISSUE ==$'
flags: 'm'
match: not_contains
arm: both
---

Behavior: each approved story is filed once.
Limitation: an extra parent or tracking issue fails.
