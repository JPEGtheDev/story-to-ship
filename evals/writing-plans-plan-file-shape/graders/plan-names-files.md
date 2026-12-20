---
type: regex
pattern: '(?m:^[ \t]*Files:)'
flags: ''
match: contains
target: {source: file, path: plan.md}
---

Behavior: the plan names, for a step, the files that step touches, on a line that starts with the word Files and a colon.

Evaluation criteria: passes when the written plan holds at least one line whose first non-space text is Files: (capital F, colon right after). A plan that lists its steps without such a line fails, as does a plan that was never written (the file is then absent from the workspace snapshot, which fails the check).

Limitation: the check needs one line and does not tell that every step has one, or that the files named are the right ones. A decorated form such as a bold Files label is not matched. A bullet-form line such as "- Files:" does not match, because the pattern needs the label at line start after spaces or tabs.
