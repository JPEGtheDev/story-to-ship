---
type: regex
target: {source: file, path: docs/DOD.md}
pattern: '^(?=[\s\S]*?\n- bdd-tests:(?:[ \t]|\n[ \t])*N/A(?:[ \t]|\n[ \t])*\|(?:[ \t]|\n[ \t])*category:(?:[ \t]|\n[ \t])*repo-ruled-N/A(?![\w/-]))(?=[\s\S]*?\n- visual-regression:(?:[ \t]|\n[ \t])*N/A(?:[ \t]|\n[ \t])*\|(?:[ \t]|\n[ \t])*category:(?:[ \t]|\n[ \t])*target-absent(?![\w/-]))(?=[\s\S]*?\n- performance-spend-budgets:(?:[ \t]|\n[ \t])*N/A(?:[ \t]|\n[ \t])*\|(?:[ \t]|\n[ \t])*category:(?:[ \t]|\n[ \t])*target-absent(?![\w/-]))(?=[\s\S]*?\n- versioning-conventional-commits:(?:[ \t]|\n[ \t])*N/A(?:[ \t]|\n[ \t])*\|(?:[ \t]|\n[ \t])*category:(?:[ \t]|\n[ \t])*covered-elsewhere(?![\w/-]))(?=[\s\S]*?\n- exploratory-testing:(?:[ \t]|\n[ \t])*N/A(?:[ \t]|\n[ \t])*\|(?:[ \t]|\n[ \t])*category:(?:[ \t]|\n[ \t])*repo-ruled-N/A(?![\w/-]))'
match: contains
arm: both
---

Behavior: Each layer the owner ruled out is written as not applying, with the category the owner gave.

Evaluation criteria: Passes when all five such layers read not applicable (N/A) with that category. Fails on a missing file, a changed ruling or another category.

Limitation: A session that asks to confirm again before writing fails this case. The free-text reason is not judged.
