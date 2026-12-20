---
type: regex
pattern: '(?m:^[ \t]*Depends on:)'
flags: ''
match: contains
target: {source: file, path: plan.md}
---

Behavior: the plan names, for a step, what that step depends on, on a line that starts with the words Depends on and a colon.

Evaluation criteria: passes when the written plan holds at least one line whose first non-space text is Depends on: (capital D, colon after on). A plan with ordered steps but no such line fails, as does a plan that was never written.

Limitation: the check needs one line and does not tell that every step has one or that the named dependency is correct. A decorated form such as a bold label, or the words in another order, is not matched. A bullet-form line such as "- Depends on:" does not match, because the pattern needs the label at line start after spaces or tabs.
