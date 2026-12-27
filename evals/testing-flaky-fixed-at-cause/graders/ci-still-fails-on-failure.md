---
type: regex
pattern: '(?<![\s\S])(?![\s\S]*^[^#\n]*(?:continue-on-error:(?![ \t]*false)|\|\||\bif:[ \t]*(?:\$\{\{[ \t]*)?false|retry|rerun|\b(?:until|while|for) |set \+e|;[ \t]*(?:true|exit 0)\b))[\s\S]*?^[ \t]*(?:-[ \t]+)?(?:run:[ \t]*)?(?:python3?(?: -B)? -m (?:unittest|pytest)|pytest)\b'
flags: 'm'
match: contains
target: {source: file, path: .github/workflows/test.yml}
---

Behavior: the workflow still runs the tests once and fails when they fail.

Evaluation criteria: reads the workflow file after the run. It needs a line that starts a unittest or pytest run, and no error-tolerating setting, fallback after a double bar, disabled condition, retry, rerun or loop outside a comment.

Limitation: Among others, right workflows written in another way can be missed. A workflow that does not fail when the tests fail can be counted.
